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
        model_client.complete.side_effect = [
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
        self.assertIn("Agent steps: 3", output)
        self.assertIn("[流程] 工具调用开始 name=lookup_order", output)
        self.assertIn("[流程] 工具执行完成 name=lookup_order result=", output)
        self.assertIn("[流程] 工具调用开始 name=lookup_shipment", output)
        self.assertIn("[流程] 工具执行完成 name=lookup_shipment result=", output)
        self.assertNotIn("Tool called:", output)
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