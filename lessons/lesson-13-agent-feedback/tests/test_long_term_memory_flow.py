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


class LongTermMemoryFlowTests(unittest.TestCase):
    """验证显式保存的事实会影响新 Session 的客服请求。"""

    def test_saved_fact_is_injected_into_a_later_session(self):
        """验证新 Session 的请求包含当前用户之前保存的事实。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_client.complete.return_value = json.dumps(
            {"category": "general", "summary": "A helpful answer", "sources": []}
        )
        stdout = StringIO()
        stderr = StringIO()
        log_capture = self.assertLogs(level="INFO")
        with tempfile.TemporaryDirectory() as directory:
            memory_store = LongTermMemoryStore(Path(directory) / "memory.json")
            with (
                patch("main.Settings.from_env", return_value=settings),
                patch("main.ModelClient", return_value=model_client),
                patch("main.LongTermMemoryStore", return_value=memory_store),
                patch(
                    "app.session.store.uuid4",
                    side_effect=[Mock(hex="session-one"), Mock(hex="session-two")],
                ),
                patch(
                    "builtins.input",
                    side_effect=[
                        "customer-a",
                        "/remember prefers concise replies",
                        "/new",
                        "What are your hours?",
                        "/quit",
                    ],
                ),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
                log_capture as captured_logs,
            ):
                result = main()

        self.assertEqual(result, 0)
        self.assertNotIn("Memory storage failed", stderr.getvalue())
        self.assertNotIn("Could not save fact", stderr.getvalue())
        self.assertIn("Saved fact.", stdout.getvalue())
        self.assertIn("session-two", stdout.getvalue())
        messages = model_client.complete.call_args.args[0]
        self.assertIn("prefers concise replies", messages[0]["content"])
        self.assertEqual(messages[-1]["content"], "What are your hours?")
        logs = "\n".join(captured_logs.output)
        self.assertIn("长期记忆已保存", logs)
        self.assertIn("长期记忆读取", logs)
        self.assertIn("prefers concise replies", logs)


if __name__ == "__main__":
    unittest.main()