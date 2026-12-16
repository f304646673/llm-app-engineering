import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from main import main


class StructuredOutputFlowTests(unittest.TestCase):
    """验证 Loop 可以直接完成不需要工具的结构化答复。"""

    def test_displays_direct_final_response_without_tool_call(self):
        """验证模型直接返回 final 时展示校验后的字段并结束任务。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_client.complete.return_value = json.dumps(
            {
                "type": "final",
                "category": "shipping",
                "summary": "Use the tracking link in the confirmation email.",
                "sources": ["shipping-tracking"],
            }
        )
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch("main.Settings.from_env", return_value=settings),
            patch("main.ModelClient", return_value=model_client),
            patch("builtins.input", return_value="How do I track my order?"),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        self.assertIn("Category: shipping", stdout.getvalue())
        self.assertIn("Sources: shipping-tracking", stdout.getvalue())
        self.assertEqual(
            [message["role"] for message in model_client.complete.call_args.args[0]],
            ["system", "user"],
        )
        self.assertEqual(model_client.complete.call_count, 1)
        self.assertEqual(stderr.getvalue(), "")


if __name__ == "__main__":
    unittest.main()