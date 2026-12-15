import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from app.config import Settings
from app.memory import LongTermMemoryStore
from main import main


def _tool_request(name, arguments):
    """构造集成流程使用的模型工具请求。

    Args:
        name: 工具名称。
        arguments: 工具参数。

    Returns:
        JSON 格式的模型工具请求。
    """
    return json.dumps({"type": "tool_call", "name": name, "arguments": arguments})


class AgentLoopFlowTests(unittest.TestCase):
    """验证有界工具循环与既有客服流程的组合。"""

    def test_multiple_tool_results_and_final_summary_flow_through_session(self):
        """验证订单和物流结果回传、最终摘要展示并进入后续请求。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_responses = [
            _tool_request("lookup_order", {"order_id": "ORD-1001"}),
            _tool_request("lookup_shipment", {"tracking_number": "TRK-1001"}),
            json.dumps(
                {
                    "type": "final",
                    "category": "shipping",
                    "summary": "ORD-1001 is in transit and due on 2026-12-18.",
                    "sources": [],
                }
            ),
            json.dumps(
                {
                    "type": "final",
                    "category": "shipping",
                    "summary": "The previous lookup found the latest tracking state.",
                    "sources": [],
                }
            ),
        ]
        stdout = StringIO()
        stderr = StringIO()

        def complete(messages):
            """检查每次模型调用前实际上下文已按序输出。"""
            visible_output = stdout.getvalue()
            context_start = visible_output.rindex("LLM 上下文组装完成")
            request_start = visible_output.rindex("LLM 请求开始")
            self.assertLess(context_start, request_start)
            request_context = visible_output[context_start:request_start]
            for index, message in enumerate(messages, start=1):
                content = json.dumps(message.get("content", ""), ensure_ascii=False)
                self.assertIn(
                    f"上下文消息[{index}/{len(messages)}] "
                    f"role={message.get('role', 'unknown')} content={content}",
                    request_context,
                )
            return model_responses.pop(0)

        model_client.complete.side_effect = complete
        with tempfile.TemporaryDirectory() as directory:
            memory_store = LongTermMemoryStore(Path(directory) / "memory.json")
            with (
                patch("main.Settings.from_env", return_value=settings),
                patch("main.ModelClient", return_value=model_client),
                patch("main.LongTermMemoryStore", return_value=memory_store),
                patch(
                    "builtins.input",
                    side_effect=[
                        "customer-a",
                        "Track order ORD-1001",
                        "What was the delivery estimate?",
                        "/quit",
                    ],
                ),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                result = main()

        self.assertEqual(result, 0)
        output = stdout.getvalue()
        context_start = output.index("第 1 次 LLM 上下文组装完成")
        request_start = output.index("第 1 次 LLM 请求开始", context_start)
        request_context = output[context_start:request_start]
        self.assertIn('上下文消息[1/2] role=system content=', request_context)
        self.assertIn(
            '上下文消息[2/2] role=user content="Track order ORD-1001"',
            request_context,
        )
        self.assertNotIn("\033[", request_context)
        self.assertIn("Agent steps: 3", output)
        milestones = [
            "LLM 响应解析为工具调用：tool=lookup_order",
            "调用工具 lookup_order",
            "工具 lookup_order 返回",
            "已将工具观察加入下一次 LLM 上下文",
            "第 2 次 LLM 请求开始",
            "调用工具 lookup_shipment",
            "工具 lookup_shipment 返回",
            "已将工具观察加入下一次 LLM 上下文",
            "第 3 次 LLM 请求开始",
        ]
        position = -1
        for milestone in milestones:
            position = output.index(milestone, position + 1)
        self.assertNotIn("Tool called: ", output)
        self.assertNotIn("Tool result: ", output)
        self.assertIn("2026-12-18", output)
        self.assertNotIn("Invalid structured response", stderr.getvalue())
        second_tool_turn = model_client.complete.call_args_list[2].args[0]
        self.assertIn("Tool result for lookup_order", str(second_tool_turn))
        self.assertIn("Tool result for lookup_shipment", str(second_tool_turn))
        follow_up = model_client.complete.call_args_list[3].args[0]
        self.assertEqual(
            follow_up[-2]["content"],
            "ORD-1001 is in transit and due on 2026-12-18.",
        )
        self.assertNotIn("Tool result for lookup_order", follow_up[-2]["content"])


if __name__ == "__main__":
    unittest.main()