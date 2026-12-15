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


class StructuredOutputFlowTests(unittest.TestCase):
    """验证结构化输出驱动客服展示并安全更新短期历史。"""

    def test_invalid_response_is_not_saved_and_valid_summary_is_reused(self):
        """验证无效响应不进入历史，有效摘要进入同 Session 后续请求。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_client.complete.side_effect = [
            "not json",
            json.dumps(
                {
                    "category": "shipping",
                    "summary": "Use the tracking link in the confirmation email.",
                    "sources": ["shipping-tracking"],
                }
            ),
            json.dumps(
                {
                    "category": "shipping",
                    "summary": "Tracking updates can take up to 24 hours.",
                    "sources": ["shipping-tracking"],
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
                        "How do I track my order?",
                        "How long do updates take?",
                        "Can you explain the source?",
                        "/quit",
                    ],
                ),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                result = main()

        self.assertEqual(result, 0)
        self.assertIn("Invalid structured response", stderr.getvalue())
        self.assertIn("Category: shipping", stdout.getvalue())
        self.assertIn("Sources: shipping-tracking", stdout.getvalue())
        first_retry_messages = model_client.complete.call_args_list[1].args[0]
        follow_up_messages = model_client.complete.call_args_list[2].args[0]
        self.assertEqual(
            [message["role"] for message in first_retry_messages], ["system", "user"]
        )
        self.assertEqual(
            [message["role"] for message in follow_up_messages],
            ["system", "user", "assistant", "user"],
        )
        self.assertEqual(
            follow_up_messages[2]["content"],
            "Use the tracking link in the confirmation email.",
        )


if __name__ == "__main__":
    unittest.main()