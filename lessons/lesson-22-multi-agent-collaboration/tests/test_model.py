import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from app.config import Settings
from app.model import ModelClient


class ModelClientTests(unittest.TestCase):
    """验证父课模型客户端的请求边界和流程日志。"""

    def test_logs_full_http_bodies_and_redacts_credentials(self):
        """验证请求和响应 JSON 可见且日志不泄露 API Key。"""
        settings = Settings(
            api_key="test-secret",
            base_url="https://model.example/v1",
            model="test-model",
        )
        response_body = {
            "id": "response-1",
            "choices": [
                {"message": {"content": "{\"type\":\"tool_call\"}"}}
            ],
        }
        response = io.BytesIO(json.dumps(response_body).encode("utf-8"))
        output = io.StringIO()

        with redirect_stdout(output):
            with patch(
                "app.model.client.urllib.request.urlopen", return_value=response
            ) as urlopen:
                result = ModelClient(settings).complete(
                    [
                        {"role": "system", "content": "order specialist"},
                        {"role": "user", "content": "lookup ORD-1001"},
                    ]
                )

        request = urlopen.call_args.args[0]
        sent_body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(sent_body["model"], "test-model")
        self.assertEqual(len(sent_body["messages"]), 2)
        self.assertEqual(result, '{"type":"tool_call"}')
        self.assertIn("[LLM请求体]", output.getvalue())
        self.assertIn('"role": "system"', output.getvalue())
        self.assertIn("[LLM返回体]", output.getvalue())
        self.assertIn('"id": "response-1"', output.getvalue())
        self.assertNotIn("test-secret", output.getvalue())


if __name__ == "__main__":
    unittest.main()