import io
import json
import os
import sys
import unittest
from unittest.mock import patch

from app.config import ConfigurationError, Settings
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

    def test_sends_chat_request_and_returns_text(self):
        """验证请求参数、实时日志顺序和模型返回文本，不访问真实网络。"""
        response_body = {
            "choices": [{"message": {"content": "Hello from the model. test-key"}}]
        }
        response = io.BytesIO(json.dumps(response_body).encode("utf-8"))

        output = io.StringIO()
        output.isatty = lambda: False
        messages = [{"role": "user", "content": "Hello test-key"}]

        def capture_request(*args, **kwargs):
            """验证上下文先于 HTTP 调用出现，再返回模拟响应。"""
            self.assertIn('role=user content="Hello [REDACTED]"', output.getvalue())
            self.assertNotIn("Hello from the model", output.getvalue())
            return response

        with patch("app.model.client.urllib.request.urlopen", side_effect=capture_request) as urlopen:
            with patch("app.console.sys.stdout", output):
                with self.assertLogs("app.model.client", level="INFO") as captured_logs:
                    answer = ModelClient(self.settings).complete(messages)

        request = urlopen.call_args.args[0]
        sent_body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(answer, "Hello from the model. test-key")
        self.assertEqual(request.full_url, "https://example.test/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(sent_body["model"], "test-model")
        self.assertEqual(sent_body["messages"][0]["content"], "Hello test-key")
        process_output = output.getvalue()
        self.assertIn('role=user content="Hello [REDACTED]"', process_output)
        self.assertIn('LLM 响应 content="Hello from the model. [REDACTED]"', process_output)
        self.assertNotIn(self.settings.api_key, process_output)
        self.assertNotIn("payload=", "\n".join(captured_logs.output))

    def test_process_output_uses_tty_color_and_flush(self):
        """验证 TTY 流程输出使用专属颜色且立即刷新。"""
        from app.console import print_process

        class TTYOutput(io.StringIO):
            """记录刷新次数的模拟终端输出流。"""

            def __init__(self):
                """初始化模拟终端流。"""
                super().__init__()
                self.flush_count = 0

            def isatty(self):
                """标记该输出流为终端。"""
                return True

            def flush(self):
                """记录显式刷新并刷新内存缓冲区。"""
                self.flush_count += 1
                super().flush()

        output = TTYOutput()
        with patch("app.console.sys.stdout", output):
            print_process("实时事件")

        self.assertIn("\x1b[35m[流程] 实时事件\x1b[0m", output.getvalue())
        self.assertEqual(output.flush_count, 1)

    def test_non_tty_process_output_has_no_ansi(self):
        """验证重定向输出为纯文本且不包含 ANSI 控制码。"""
        from app.console import print_process

        output = io.StringIO()
        output.isatty = lambda: False
        with patch("app.console.sys.stdout", output):
            print_process("纯文本事件")

        self.assertEqual(output.getvalue(), "[流程] 纯文本事件\n")
        self.assertNotIn("\x1b[", output.getvalue())

    def test_response_is_printed_without_provider_envelope(self):
        """验证只展示模型文本，不输出供应商响应封装。"""
        response_body = {
            "choices": [{"message": {"content": "Private model response"}}]
        }
        response = io.BytesIO(json.dumps(response_body).encode("utf-8"))
        output = io.StringIO()
        output.isatty = lambda: False

        with patch("app.console.sys.stdout", output):
            with patch("app.model.client.urllib.request.urlopen", return_value=response):
                ModelClient(self.settings).complete(
                    [{"role": "user", "content": "Private user prompt"}]
                )

        process_output = output.getvalue()
        self.assertIn("Private user prompt", process_output)
        self.assertIn("Private model response", process_output)
        self.assertNotIn('"choices"', process_output)
        self.assertNotIn("payload=", process_output)

    def test_context_is_numbered_and_printed_before_each_request(self):
        """验证连续请求的真实上下文按序号在调用前展示。"""
        responses = [
            io.BytesIO(
                json.dumps({"choices": [{"message": {"content": "first answer"}}]}).encode()
            ),
            io.BytesIO(
                json.dumps({"choices": [{"message": {"content": "second answer"}}]}).encode()
            ),
        ]
        output = io.StringIO()
        output.isatty = lambda: False

        with patch("app.console.sys.stdout", output):
            with patch("app.model.client.urllib.request.urlopen", side_effect=responses):
                client = ModelClient(self.settings)
                client.complete([{"role": "system", "content": "first context"}])
                client.complete([{"role": "user", "content": "second context"}])

        process_output = output.getvalue()
        for step, role, context, answer in (
            (1, "system", "first context", "first answer"),
            (2, "user", "second context", "second answer"),
        ):
            context_event = (
                f'第 {step} 次 LLM 上下文消息[1/1] role={role} content="{context}"'
            )
            self.assertIn(f"第 {step} 次 LLM 响应 content=\"{answer}\"", process_output)
            self.assertLess(
                process_output.index(context_event),
                process_output.index(f"第 {step} 次 LLM 请求开始"),
            )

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