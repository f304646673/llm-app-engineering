import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from main import main


class RetrievalFlowTests(unittest.TestCase):
    """验证检索片段和来源进入单次客服请求。"""

    def test_retrieved_source_is_sent_to_model_and_shown(self):
        """验证相关文档进入当前请求并在回答后显示来源。"""
        model_client = Mock()
        model_client.complete.return_value = "Use the tracking link in your email."
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test-key", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=model_client),
            patch("builtins.input", return_value="How do I track my order?"),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        messages = model_client.complete.call_args.args[0]
        self.assertIn("[shipping-tracking]", messages[0]["content"])
        self.assertIn("tracking link", messages[0]["content"])
        self.assertEqual(messages[1]["content"], "How do I track my order?")
        self.assertIn("Sources: shipping-tracking", stdout.getvalue())
        self.assertNotIn("Could not prepare request context", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()