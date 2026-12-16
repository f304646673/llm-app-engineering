import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from main import main


class StructuredOutputFlowTests(unittest.TestCase):
    """验证结构化输出驱动客服展示并安全更新短期历史。"""

    def test_displays_validated_fields_from_parent_context(self):
        """验证有效结构响应被展示且请求保留父课上下文。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_client.complete.return_value = json.dumps(
            {
                "category": "shipping",
                "summary": "Use the tracking link in the confirmation email.",
                "sources": [],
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
        self.assertIn(
            "Summary: Use the tracking link in the confirmation email.",
            stdout.getvalue(),
        )
        self.assertIn("Sources: None", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")
        messages = model_client.complete.call_args.args[0]
        self.assertEqual(
            [message["role"] for message in messages], ["system", "user"]
        )
        self.assertIn('"sources" (array of source ID strings)', messages[0]["content"])
        self.assertEqual(
            messages[1]["content"],
            "How do I track my order?",
        )

    def test_invalid_response_returns_failure_without_success_fields(self):
        """验证无效结构响应报错并返回失败状态。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_client.complete.return_value = "not json"
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch("main.Settings.from_env", return_value=settings),
            patch("main.ModelClient", return_value=model_client),
            patch("builtins.input", return_value="Classify this request"),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("Invalid structured response", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()