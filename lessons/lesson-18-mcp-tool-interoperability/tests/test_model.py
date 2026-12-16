import io
import json
import logging
import os
import unittest
from unittest.mock import Mock, patch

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
        """验证请求参数、实时流程日志和模型文本，不访问真实网络。"""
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

        with patch("app.console.sys.stdout", output):
            with patch(
                "app.model.client.urllib.request.urlopen", side_effect=capture_request
            ) as urlopen:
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

    def test_process_output_includes_full_request_and_response_bodies(self):
        """验证流程输出包含完整请求体和响应 body。"""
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
        self.assertIn('[LLM请求体] 第 1 次 LLM HTTP 请求体:', process_output)
        self.assertIn('"model": "test-model"', process_output)
        self.assertIn("Private user prompt", process_output)
        self.assertIn("Private model response", process_output)
        self.assertIn('[LLM返回体] 第 1 次 LLM HTTP 返回体:', process_output)
        self.assertIn('"choices": [', process_output)

    def test_console_output_is_tty_aware_and_flushes(self):
        """验证 TTY 彩色输出、重定向纯文本和逐条 flush。"""
        from app.console import print_process

        class TrackingOutput(io.StringIO):
            """记录终端类型和刷新次数的输出流。"""

            def __init__(self, is_tty):
                """创建指定终端类型的测试输出流。"""
                super().__init__()
                self._is_tty = is_tty
                self.flush_count = 0

            def isatty(self):
                """返回测试流配置的终端状态。"""
                return self._is_tty

            def flush(self):
                """记录显式刷新并刷新内存缓冲区。"""
                self.flush_count += 1
                super().flush()

        tty_output = TrackingOutput(True)
        with patch("app.console.sys.stdout", tty_output):
            print_process("实时事件")
        self.assertIn("\x1b[35m[流程] 实时事件\x1b[0m", tty_output.getvalue())
        self.assertEqual(tty_output.flush_count, 1)

        redirected_output = TrackingOutput(False)
        with patch("app.console.sys.stdout", redirected_output):
            print_process("重定向事件")
        self.assertEqual(redirected_output.getvalue(), "[流程] 重定向事件\n")
        self.assertNotIn("\x1b[", redirected_output.getvalue())
        self.assertEqual(redirected_output.flush_count, 1)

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
        for step, context, answer in (
            (1, "first context", "first answer"),
            (2, "second context", "second answer"),
        ):
            context_marker = f"第 {step} 次 LLM 上下文消息[1/1]"
            context_position = process_output.index(context_marker)
            request_position = process_output.index(f"第 {step} 次 LLM 请求开始")
            response_position = process_output.index(
                f"第 {step} 次 LLM 响应 content=\"{answer}\""
            )
            self.assertIn(context, process_output[context_position:request_position])
            self.assertLess(context_position, request_position)
            self.assertLess(request_position, response_position)

    def test_context_and_response_use_distinct_tty_colors(self):
        """验证模型请求上下文与归一响应使用不同 TTY 颜色。"""
        response_body = {"choices": [{"message": {"content": "Colored response"}}]}
        response = io.BytesIO(json.dumps(response_body).encode("utf-8"))
        output = Mock()
        output.isatty.return_value = True

        with patch("app.console.sys.stdout", output):
            with patch("app.model.client.urllib.request.urlopen", return_value=response):
                ModelClient(self.settings).complete(
                    [{"role": "user", "content": "Colored prompt"}]
                )

        rendered = "".join(call.args[0] for call in output.write.call_args_list)
        context_position = rendered.index("\033[36m[LLM上下文]")
        request_body_position = rendered.index("\033[36m[LLM请求体]")
        response_body_position = rendered.index("\033[32m[LLM返回体]")
        response_position = rendered.index("\033[32m[LLM响应]")
        self.assertLess(context_position, response_position)
        self.assertLess(request_body_position, response_body_position)
        self.assertIn('role=user content="Colored prompt"', rendered)
        self.assertIn('content="Colored response"', rendered)
        self.assertGreaterEqual(output.flush.call_count, 4)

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