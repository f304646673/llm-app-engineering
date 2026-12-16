import json
import unittest

from app.output import OutputValidationError, SupportResponse, parse_response


class StructuredOutputTests(unittest.TestCase):
    """验证客服 JSON 响应的解析和严格字段校验。"""

    def test_parses_valid_response_and_normalizes_whitespace(self):
        """验证有效响应解析为稳定的数据对象并清理字段空白。"""
        response = parse_response(
            json.dumps(
                {
                    "category": " shipping ",
                    "summary": " Use the tracking link. ",
                    "sources": [" shipping-tracking "],
                }
            )
        )

        self.assertEqual(
            response,
            SupportResponse(
                category="shipping",
                summary="Use the tracking link.",
                sources=["shipping-tracking"],
            ),
        )

    def test_rejects_invalid_json_and_non_object_values(self):
        """验证非法 JSON、JSON 数组和非文本响应均被拒绝。"""
        for raw_response in ("not json", "[]", None):
            with self.subTest(raw_response=raw_response):
                with self.assertRaises(OutputValidationError):
                    parse_response(raw_response)

    def test_rejects_missing_extra_and_wrongly_typed_fields(self):
        """验证字段缺失、多余字段和字段类型错误均被拒绝。"""
        invalid_responses = [
            {"category": "shipping", "summary": "A summary"},
            {
                "category": "shipping",
                "summary": "A summary",
                "sources": [],
                "extra": True,
            },
            {"category": "", "summary": "A summary", "sources": []},
            {"category": "shipping", "summary": " ", "sources": []},
            {"category": "shipping", "summary": "A summary", "sources": [1]},
        ]
        for payload in invalid_responses:
            with self.subTest(payload=payload):
                with self.assertRaises(OutputValidationError):
                    parse_response(json.dumps(payload))


if __name__ == "__main__":
    unittest.main()