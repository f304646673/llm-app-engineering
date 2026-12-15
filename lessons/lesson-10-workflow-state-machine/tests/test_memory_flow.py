import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from app.model import ModelAPIError
from main import main


class ShortTermMemoryFlowTests(unittest.TestCase):
    """验证短期历史实际影响后续的模型请求。"""

    def test_history_is_sent_only_after_successful_turns(self):
        """验证成功轮次进入后续请求，失败轮次不会写入历史。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_client.complete.side_effect = [
            json.dumps(
                {
                    "category": "general",
                    "summary": "first answer",
                    "sources": [],
                }
            ),
            ModelAPIError("temporary failure"),
            json.dumps(
                {
                    "category": "general",
                    "summary": "recovered answer",
                    "sources": [],
                }
            ),
        ]
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch("main.Settings.from_env", return_value=settings),
            patch("main.ModelClient", return_value=model_client),
            patch("app.session.store.uuid4", return_value=Mock(hex="session-a")),
            patch(
                "builtins.input",
                side_effect=[
                    "customer-001",
                    "first question",
                    "failed question",
                    "follow up",
                    "/quit",
                ],
            ),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        first_messages = model_client.complete.call_args_list[0].args[0]
        failed_messages = model_client.complete.call_args_list[1].args[0]
        retry_messages = model_client.complete.call_args_list[2].args[0]
        self.assertEqual([message["role"] for message in first_messages], ["system", "user"])
        self.assertEqual(
            [message["role"] for message in failed_messages], ["system", "user", "assistant", "user"]
        )
        self.assertEqual(
            [message["role"] for message in retry_messages], ["system", "user", "assistant", "user"]
        )
        self.assertEqual(retry_messages[-1]["content"], "follow up")
        self.assertNotIn("failed question", str(retry_messages))
        self.assertIn("Model request failed", stderr.getvalue())
        self.assertIn("Summary: recovered answer", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()