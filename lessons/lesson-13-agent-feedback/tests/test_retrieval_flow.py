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


class RetrievalFlowTests(unittest.TestCase):
    """验证检索片段和来源进入前课客服流程。"""

    def test_retrieved_source_is_sent_to_model_and_shown(self):
        """验证相关文档进入模型上下文并在回答后显示来源。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_client.complete.return_value = json.dumps(
            {
                "category": "shipping",
                "summary": "Use the tracking link in your email.",
                "sources": ["shipping-tracking"],
            }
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
                    "builtins.input",
                    side_effect=[
                        "customer-a",
                        "How do I track my order?",
                        "/quit",
                    ],
                ),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
                log_capture as captured_logs,
            ):
                result = main()

        self.assertEqual(result, 0)
        messages = model_client.complete.call_args.args[0]
        self.assertIn("[shipping-tracking]", messages[0]["content"])
        self.assertIn("tracking link", messages[0]["content"])
        self.assertIn("Sources: shipping-tracking", stdout.getvalue())
        self.assertNotIn("Could not prepare request context", stderr.getvalue())
        logs = "\n".join(captured_logs.output)
        self.assertIn("长期记忆读取", logs)
        self.assertIn("检索完成", logs)
        self.assertIn("shipping-tracking", logs)
        self.assertIn("客服上下文来源", logs)


if __name__ == "__main__":
    unittest.main()