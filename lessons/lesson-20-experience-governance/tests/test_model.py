import io
import json
import logging
import os
import unittest
from unittest.mock import patch

from app.config import ConfigurationError, Settings
from app.console import _InfoColorFormatter
from app.model import ModelAPIError, ModelClient


class SettingsTests(unittest.TestCase):
    """验证环境变量配置读取与必需项校验。"""

    def test_reads_required_settings_from_environment(self):
        """验证配置值读取、清理和超时转换。"""
        environment = {
            "LLM_API_KEY": "test-key",
            "LLM_MODEL": "test-model",
            "LLM_BASE_URL": "https://example.test/v1/",
            "LLM_TIMEOUT_SECONDS": "12",
        }
        with patch.dict(os.environ, environment, clear=True):
            settings = Settings.from_env()

        self.assertEqual(settings.api_key, "test-key")
        self.assertEqual(settings.model, "test-model")
        self.assertEqual(settings.base_url, "https://example.test/v1")
        self.assertEqual(settings.timeout_seconds, 12)

    def test_requires_api_key(self):
        """验证缺少 API Key 时抛出配置异常。"""
        with patch.dict(os.environ, {"LLM_MODEL": "test-model"}, clear=True):
            with self.assertRaisesRegex(ConfigurationError, "LLM_API_KEY"):
                Settings.from_env()


class ModelClientTests(unittest.TestCase):
    """验证模型请求构造及响应解析。"""

    def setUp(self):
        """为每项模型客户端测试准备固定配置。"""
        self.settings = Settings(
            api_key="test-key",
            base_url="https://example.test/v1",
            model="test-model",
        )

    def test_info_log_color_is_blue_only_for_tty(self):
        """验证 INFO 日志 TTY 统一为蓝色且重定向时没有 ANSI。"""
        record = logging.LogRecord(
            "sample", logging.INFO, __file__, 1, "ready", (), None
        )

        for is_tty, expected in (
            (True, "\033[34mINFO sample: ready\033[0m"),
            (False, "INFO sample: ready"),
        ):
            stream = io.StringIO()
            stream.isatty = lambda is_tty=is_tty: is_tty
            formatter = _InfoColorFormatter("%(levelname)s %(name)s: %(message)s", stream)
            self.assertEqual(formatter.format(record), expected)

    def test_sends_chat_request_and_returns_text(self):
        """验证请求参数正确且返回模型文本，不访问真实网络。"""
        response_body = {
            "choices": [{"message": {"content": "Hello from the model. test-key"}}]
        }
        response = io.BytesIO(json.dumps(response_body).encode("utf-8"))
        output = io.StringIO()
        output.isatty = lambda: False

        with patch("app.console.sys.stdout", output):
            with self.assertLogs("app.model.client", level="DEBUG") as captured_logs:
                with patch(
                    "app.model.client.urllib.request.urlopen", return_value=response
                ) as urlopen:
                    answer = ModelClient(self.settings).complete(
                        [{"role": "user", "content": "Hello test-key"}]
                    )

        request = urlopen.call_args.args[0]
        sent_body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(answer, "Hello from the model. test-key")
        self.assertEqual(request.full_url, "https://example.test/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(sent_body["model"], "test-model")
        self.assertEqual(sent_body["messages"][0]["content"], "Hello test-key")
        log_output = "\n".join(captured_logs.output)
        process_output = output.getvalue()
        self.assertIn("[LLM请求体]", process_output)
        self.assertIn('"model": "test-model"', process_output)
        self.assertIn("[LLM返回体]", process_output)
        self.assertIn('"choices": [', process_output)
        self.assertNotIn(self.settings.api_key, process_output)
        self.assertIn('[LLM响应] 第 1 次 LLM 响应 content="Hello from the model. [REDACTED]"', output.getvalue())
        self.assertIn("message_count=1", log_output)
        self.assertNotIn("Hello test-key", log_output)
        self.assertNotIn("payload=", log_output)
        self.assertNotIn(self.settings.api_key, log_output)

    def test_debug_logs_exclude_payload_while_stdout_shows_response(self):
        """验证正文以结构化 stdout 输出，DEBUG logger 不打印请求或响应 payload。"""
        response_body = {
            "choices": [{"message": {"content": "Private model response"}}]
        }
        response = io.BytesIO(json.dumps(response_body).encode("utf-8"))
        output = io.StringIO()
        output.isatty = lambda: False

        with patch("app.console.sys.stdout", output):
            with self.assertLogs("app.model.client", level="DEBUG") as captured_logs:
                with patch("app.model.client.urllib.request.urlopen", return_value=response):
                    ModelClient(self.settings).complete(
                        [{"role": "user", "content": "Private user prompt"}]
                    )

        log_output = "\n".join(captured_logs.output)
        self.assertIn("message_count=1", log_output)
        self.assertIn("response_chars=22", log_output)
        self.assertNotIn("Private user prompt", log_output)
        self.assertNotIn("Private model response", log_output)
        self.assertNotIn("payload=", log_output)
        process_output = output.getvalue()
        self.assertIn("[LLM请求体]", process_output)
        self.assertIn('"content": "Private user prompt"', process_output)
        self.assertIn("[LLM返回体]", process_output)
        self.assertIn('"choices": [', process_output)
        self.assertIn('[LLM响应] 第 1 次 LLM 响应 content="Private model response"', output.getvalue())
        self.assertNotIn(self.settings.api_key, log_output)

    def test_info_logs_show_request_stages_without_full_payload(self):
        """验证 INFO 保留请求阶段信息但不输出完整提示词和响应正文。"""
        response_body = {
            "choices": [{"message": {"content": "Private model response"}}]
        }
        response = io.BytesIO(json.dumps(response_body).encode("utf-8"))

        with self.assertLogs("app.model.client", level="INFO") as captured_logs:
            with patch("app.model.client.urllib.request.urlopen", return_value=response):
                ModelClient(self.settings).complete(
                    [{"role": "user", "content": "Private user prompt"}]
                )

        log_output = "\n".join(captured_logs.output)
        self.assertIn("LLM 请求开始", log_output)
        self.assertIn("LLM 请求完成", log_output)
        self.assertNotIn("Private user prompt", log_output)
        self.assertNotIn("Private model response", log_output)

    def test_rejects_unexpected_response_shape(self):
        """验证响应缺少消息内容时抛出模型 API 异常。"""
        response = io.BytesIO(b'{"choices": []}')
        with patch("app.model.client.urllib.request.urlopen", return_value=response):
            with self.assertRaisesRegex(ModelAPIError, "no message content"):
                ModelClient(self.settings).complete(
                    [{"role": "user", "content": "Hello"}]
                )


if __name__ == "__main__":
    unittest.main()