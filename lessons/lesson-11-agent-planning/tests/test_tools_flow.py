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


class ToolCallingFlowTests(unittest.TestCase):
    """验证工具调用和前课客服模块组合成完整交互流程。"""

    def test_tool_result_is_returned_and_final_summary_is_remembered(self):
        """验证应用执行订单工具、回传结果并只保存有效最终摘要。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_client.complete.side_effect = [
            json.dumps(
                {
                    "type": "tool_call",
                    "name": "lookup_order",
                    "arguments": {"order_id": "ORD-1001"},
                }
            ),
            json.dumps(
                {
                    "type": "final",
                    "category": "shipping",
                    "summary": "Order ORD-1001 has shipped.",
                    "sources": [],
                }
            ),
            json.dumps(
                {
                    "category": "shipping",
                    "summary": "Tracking number TRK-1001 is available.",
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
                        "Where is order ORD-1001?",
                        "What tracking number did you find?",
                        "/quit",
                    ],
                ),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                result = main()

        self.assertEqual(result, 0)
        output = stdout.getvalue()
        milestones = [
            "LLM 响应解析为工具调用：tool=lookup_order",
            "调用工具 lookup_order",
            "工具 lookup_order 返回",
            "已将工具观察加入下一次 LLM 上下文",
            "第 2 次 LLM 请求开始",
        ]
        position = -1
        for milestone in milestones:
            position = output.index(milestone, position + 1)
        self.assertNotIn("Tool called: ", output)
        self.assertNotIn("Tool result: ", output)
        self.assertIn('"tracking_number": "TRK-1001"', output)
        self.assertIn("Summary: Order ORD-1001 has shipped.", output)
        self.assertNotIn("Invalid structured response", stderr.getvalue())
        follow_up_messages = model_client.complete.call_args_list[2].args[0]
        self.assertIn("Order ORD-1001 has shipped.", str(follow_up_messages))
        self.assertNotIn("Tool result for lookup_order", follow_up_messages[1]["content"])


if __name__ == "__main__":
    unittest.main()