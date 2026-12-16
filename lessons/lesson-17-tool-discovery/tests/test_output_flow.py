import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from main import main


class StructuredOutputFlowTests(unittest.TestCase):
    """验证 Tool Use 仍支持 Lesson 02 的直接结构化回答。"""

    def test_displays_direct_final_response_without_tool_call(self):
        """验证模型可直接返回 Lesson 02 约定的结构化响应。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_client.complete.return_value = json.dumps(
            {
                "category": "support",
                "summary": "This request needs no order lookup.",
                "sources": [],
            }
        )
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

        self.assertEqual(result, 0)
        self.assertIn("Category: support", stdout.getvalue())
        self.assertIn("Sources: None", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(model_client.complete.call_count, 1)
        messages = model_client.complete.call_args.args[0]
        self.assertEqual(
            [message["role"] for message in messages], ["system", "user"]
        )
        self.assertIn("Support hours", messages[0]["content"])
        self.assertNotIn("Available tool:", messages[0]["content"])


if __name__ == "__main__":
    unittest.main()