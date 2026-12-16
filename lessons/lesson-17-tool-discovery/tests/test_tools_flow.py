import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from main import main


class ToolCallingFlowTests(unittest.TestCase):
    """验证工具调用和前课客服模块组合成完整交互流程。"""

    def test_tool_result_is_returned_to_final_model_request(self):
        """验证应用执行订单工具并将结果交给最终模型请求。"""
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
        ]
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch("main.Settings.from_env", return_value=settings),
            patch("main.ModelClient", return_value=model_client),
            patch("builtins.input", return_value="Where is order ORD-1001?"),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        output = stdout.getvalue()
        self.assertIn("[流程] 工具调用开始 name=lookup_order", output)
        self.assertIn("[流程] 工具执行完成 name=lookup_order result=", output)
        self.assertIn('"tracking_number": "TRK-1001"', output)
        self.assertNotIn("Tool called:", output)
        self.assertIn("Summary: Order ORD-1001 has shipped.", output)
        self.assertNotIn("Invalid structured response", stderr.getvalue())
        follow_up_messages = model_client.complete.call_args_list[1].args[0]
        self.assertIn("TRK-1001", str(follow_up_messages))
        self.assertIn("Tool result for lookup_order", follow_up_messages[-1]["content"])


if __name__ == "__main__":
    unittest.main()