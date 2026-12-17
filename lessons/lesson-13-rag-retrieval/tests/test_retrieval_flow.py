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
        stdout = StringIO()
        model_call_logs = []

        def complete(messages):
            """记录模型调用时已经输出的检索流程。"""
            model_call_logs.append(stdout.getvalue())
            return "Use the tracking link in your email."

        model_client.complete.side_effect = complete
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
        self.assertIn("[returns-policy]", messages[0]["content"])
        self.assertIn("tracking link", messages[0]["content"])
        self.assertEqual(messages[1]["content"], "How do I track my order?")
        self.assertIn("Sources: shipping-tracking, returns-policy", stdout.getvalue())
        self.assertIn(
            'RAG 检索开始：query="How do I track my order?"', model_call_logs[0]
        )
        self.assertIn(
            'rank=1；source=shipping-tracking；score=2；matched_terms=["order", "track"]；selected=yes',
            model_call_logs[0],
        )
        self.assertIn(
            'rank=2；source=returns-policy；score=1；matched_terms=["order"]；selected=yes',
            model_call_logs[0],
        )
        self.assertIn(
            'rank=3；source=shipping-cost；score=1；matched_terms=["order"]；selected=no',
            model_call_logs[0],
        )
        self.assertIn("RAG 已选择证据：source=shipping-tracking", model_call_logs[0])
        self.assertIn("RAG 已选择证据：source=returns-policy", model_call_logs[0])
        self.assertLess(
            model_call_logs[0].index("RAG 检索开始"),
            model_call_logs[0].index("RAG 检索完成"),
        )
        self.assertNotIn("Could not prepare request context", stderr.getvalue())

    def test_unmatched_query_is_logged_without_fabricated_sources(self):
        """验证无匹配检索会记录未命中且不把文档注入模型上下文。"""
        model_client = Mock()
        model_client.complete.return_value = "I do not have matching product information."
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test-key", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=model_client),
            patch("builtins.input", return_value="zzzzquux no-match-token"),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        messages = model_client.complete.call_args.args[0]
        self.assertNotIn("Retrieved product information", messages[0]["content"])
        self.assertIn("RAG 未命中", stdout.getvalue())
        self.assertNotIn("Sources: ", stdout.getvalue())
        self.assertNotIn("shipping-tracking", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")

    def test_api_key_in_query_is_redacted_from_retrieval_logs(self):
        """验证查询中的配置凭据及其分词不会出现在检索日志。"""
        model_client = Mock()
        model_client.complete.return_value = "No matching information."
        stdout = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test-key", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=model_client),
            patch("builtins.input", return_value="zzzzquux test-key"),
            redirect_stdout(stdout),
            redirect_stderr(StringIO()),
        ):
            result = main()

        self.assertEqual(result, 0)
        self.assertNotIn("test-key", stdout.getvalue())
        self.assertNotIn('"test"', stdout.getvalue())
        self.assertNotIn('"key"', stdout.getvalue())


if __name__ == "__main__":
    unittest.main()