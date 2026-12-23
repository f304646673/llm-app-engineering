import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from app.config import Settings
from app.model import ModelAPIError, ModelClient


class TTYStringIO(io.StringIO):
    """记录终端颜色测试中的 flush 次数。"""

    def __init__(self):
        """初始化终端模拟流和 flush 计数。"""
        super().__init__()
        self.flush_count = 0

    def isatty(self):
        """将当前流标记为交互式终端。

        Returns:
            始终返回 True。
        """
        return True

    def flush(self):
        """记录一次显式 flush 并刷新内存流。

        Returns:
            None.
        """
        self.flush_count += 1
        super().flush()


class ModelClientTests(unittest.TestCase):
    """验证父课模型客户端发送完整请求并安全记录返回体。"""

    def test_wraps_read_timeout_as_model_api_error(self):
        """验证 urlopen 直接抛出的读取超时变成可处理的模型错误。"""
        settings = Settings(
            api_key="test-secret",
            base_url="https://model.example/v1",
            model="test-model",
            timeout_seconds=2,
        )
        output = io.StringIO()

        with redirect_stdout(output):
            with patch(
                "app.model.client.urllib.request.urlopen",
                side_effect=TimeoutError("read timed out"),
            ):
                with self.assertRaisesRegex(
                    ModelAPIError, "timed out after 2 seconds"
                ):
                    ModelClient(settings).complete(
                        [{"role": "user", "content": "Check order ORD-1001"}]
                    )

        self.assertNotIn("test-secret", output.getvalue())

    def test_logs_full_http_bodies_and_redacts_credentials(self):
        """验证完整 HTTP JSON 请求/返回体可见且 API Key 不泄露。"""
        settings = Settings(
            api_key="test-secret",
            base_url="https://model.example/v1",
            model="test-model",
        )
        response_body = {
            "id": "response-1",
            "choices": [{"message": {"content": '{"type":"task_plan"}'}}],
        }
        response = io.BytesIO(json.dumps(response_body).encode("utf-8"))
        output = io.StringIO()

        with redirect_stdout(output):
            with patch(
                "app.model.client.urllib.request.urlopen", return_value=response
            ) as urlopen:
                result = ModelClient(settings).complete(
                    [
                        {"role": "system", "content": "manager context"},
                        {"role": "user", "content": "task contract"},
                    ]
                )

        request = urlopen.call_args.args[0]
        sent_body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(sent_body["model"], "test-model")
        self.assertEqual(len(sent_body["messages"]), 2)
        self.assertEqual(result, '{"type":"task_plan"}')
        self.assertIn("[LLM请求体]", output.getvalue())
        self.assertIn('"role": "system"', output.getvalue())
        self.assertIn("[LLM返回体]", output.getvalue())
        self.assertIn('"id": "response-1"', output.getvalue())
        self.assertNotIn("test-secret", output.getvalue())
        self.assertNotIn("\033[", output.getvalue())

    def test_tty_uses_distinct_colors_and_flushes_each_log(self):
        """验证终端请求体与返回体使用不同颜色且流程日志立即 flush。"""
        settings = Settings(
            api_key="test-secret",
            base_url="https://model.example/v1",
            model="test-model",
        )
        response_body = {
            "id": "response-2",
            "choices": [{"message": {"content": '{"type":"task_plan"}'}}],
        }
        response = io.BytesIO(json.dumps(response_body).encode("utf-8"))
        output = TTYStringIO()

        with redirect_stdout(output):
            with patch(
                "app.model.client.urllib.request.urlopen", return_value=response
            ):
                ModelClient(settings).complete(
                    [{"role": "system", "content": "manager context"}]
                )

        logged = output.getvalue()
        self.assertIn("\033[36m[LLM请求体]", logged)
        self.assertIn("\033[32m[LLM返回体]", logged)
        self.assertGreater(output.flush_count, 0)
        self.assertNotIn("test-secret", logged)


if __name__ == "__main__":
    unittest.main()