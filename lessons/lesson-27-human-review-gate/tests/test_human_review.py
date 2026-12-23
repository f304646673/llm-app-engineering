import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from app.config import Settings
from app.review import HumanReviewGate, ReviewError
from app.tools import ToolCallRequest
from main import main


class HumanReviewGateTests(unittest.TestCase):
    """验证单次工具审核协议的决定和参数契约。"""

    def setUp(self):
        """为每个测试准备一个模型工具提案。"""
        self.gate = HumanReviewGate()
        self.request = ToolCallRequest("lookup_order", {"order_id": "ORD-1001"})

    def test_approve_returns_the_original_request(self):
        """验证批准原样放行模型请求。"""
        self.assertIs(self.gate.decide(self.request, "approve"), self.request)

    def test_modify_returns_new_arguments_without_mutating_proposal(self):
        """验证修改参数生成新请求且保留原始提案。"""
        modified_arguments = {"order_id": "ORD-1002"}

        reviewed = self.gate.decide(self.request, "modify", modified_arguments)

        self.assertEqual(reviewed.name, self.request.name)
        self.assertEqual(reviewed.arguments, modified_arguments)
        self.assertEqual(self.request.arguments, {"order_id": "ORD-1001"})
        self.assertIsNot(reviewed.arguments, modified_arguments)

    def test_reject_returns_no_request(self):
        """验证拒绝结果不包含可执行工具请求。"""
        self.assertIsNone(self.gate.decide(self.request, "reject"))

    def test_rejects_unknown_decision_and_invalid_modifications(self):
        """验证未知决定和非 JSON object 修改均被拒绝。"""
        with self.assertRaises(ReviewError):
            self.gate.decide(self.request, "later")
        with self.assertRaises(ReviewError):
            self.gate.decide(self.request, "modify", ["ORD-1002"])
        with self.assertRaises(ReviewError):
            self.gate.decide(self.request, "approve", {"order_id": "ORD-1002"})
        with self.assertRaises(ReviewError):
            self.gate.decide(self.request, "reject", {"order_id": "ORD-1002"})


class ReviewGateCliTests(unittest.TestCase):
    """验证课程入口将工具描述和人工审核接入当前请求。"""

    def test_demo_shows_approve_modify_and_reject_outcomes(self):
        """验证离线 demo 展示三种决定及其工具执行差异。"""
        output = StringIO()
        with redirect_stdout(output):
            result = main(["--demo"])

        rendered = output.getvalue()
        self.assertEqual(result, 0)
        self.assertIn("=== approve ===", rendered)
        self.assertIn("=== modify ===", rendered)
        self.assertIn("=== reject ===", rendered)
        self.assertIn("Tool execution count: 0", rendered)
        self.assertIn("Executed arguments: ORD-1002", rendered)

    def test_invalid_arguments_print_usage(self):
        """验证入口拒绝未登记的命令行选项。"""
        error_output = StringIO()
        with patch("sys.stderr", error_output):
            result = main(["--unknown"])

        self.assertEqual(result, 2)
        self.assertIn("Usage:", error_output.getvalue())

    def test_interactive_request_includes_tool_description_and_review(self):
        """验证本次请求包含工具契约并在人审后继续执行。"""
        tool_call = json.dumps(
            {
                "type": "tool_call",
                "name": "lookup_order",
                "arguments": {"order_id": "ORD-1001"},
            }
        )
        final = json.dumps(
            {
                "type": "final",
                "category": "shipping",
                "summary": "The order shipped.",
                "sources": ["lookup_order"],
            }
        )
        settings = Settings("key", "https://example.test/v1", "test-model")
        with (
            patch("main.Settings.from_env", return_value=settings),
            patch(
                "builtins.input",
                side_effect=["Where is ORD-1001?", "approve"],
            ) as user_input,
            patch("main.ModelClient") as model_client,
        ):
            model_client.return_value.complete.side_effect = [tool_call, final]
            output = StringIO()
            with redirect_stdout(output):
                result = main([])

        self.assertEqual(result, 0)
        first_request_messages = model_client.return_value.complete.call_args_list[0].args[0]
        system_instructions = first_request_messages[0]["content"]
        self.assertIn("lookup_order(order_id: string)", system_instructions)
        self.assertIn(
            '{"type":"tool_call","name":"lookup_order",'
            '"arguments":{"order_id":"ORD-1234"}}',
            system_instructions,
        )
        self.assertEqual(
            first_request_messages[1]["content"], "Where is ORD-1001?"
        )
        self.assertIn("人工审核待决", output.getvalue())
        self.assertIn("Category: shipping", output.getvalue())
        self.assertEqual(user_input.call_count, 2)


if __name__ == "__main__":
    unittest.main()