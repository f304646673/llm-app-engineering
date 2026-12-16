import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, call, patch

from app.config import Settings
from app.model import ModelClient
from app.task import TaskContractBuilder
from main import main


class TaskContractBuilderTests(unittest.TestCase):
    """验证缺失订单信息的澄清判定与任务契约字段。"""

    def setUp(self):
        """初始化待测任务契约构造器。"""
        self.builder = TaskContractBuilder()

    def test_requests_clarification_when_order_id_is_missing(self):
        """验证订单物流任务未提供订单号时不会生成契约。"""
        self.assertIsNone(self.builder.build("Check shipping status"))
        self.assertIsNone(self.builder.build("帮我查询订单物流"))

    def test_builds_contract_after_order_id_is_provided(self):
        """验证补充有效订单号后契约具有目标、约束、假设和成功条件。"""
        contract = self.builder.build(
            "Check shipping status\nClarification: ORD-1001"
        )

        self.assertIsNotNone(contract)
        self.assertEqual(contract.order_id, "ORD-1001")
        self.assertIn("Check shipping status", contract.goal)
        self.assertTrue(contract.constraints)
        self.assertIn("ORD-1001 是用户指定的查询对象", contract.assumptions[0])
        self.assertTrue(any("sources" in item for item in contract.success_criteria))
        prompt = contract.to_prompt()
        self.assertIn('"constraints"', prompt)
        self.assertIn('"success_criteria"', prompt)

    def test_keeps_non_order_task_without_forcing_clarification(self):
        """验证非订单请求仍可生成通用契约，不触发无关澄清。"""
        contract = self.builder.build("Explain the store return policy")

        self.assertIsNotNone(contract)
        self.assertIsNone(contract.order_id)
        self.assertEqual(contract.goal, "Explain the store return policy")

    def test_rejects_empty_request(self):
        """验证空请求无法形成任务契约。"""
        with self.assertRaises(ValueError):
            self.builder.build("  ")


class TaskContractFlowTests(unittest.TestCase):
    """验证澄清后的契约控制父课规划器的真实请求上下文。"""

    @staticmethod
    def _plan(order_id):
        """构造订单查询的 mock 规划响应。

        Args:
            order_id: 当前契约中的订单号。

        Returns:
            符合规划协议的 JSON 文本。
        """
        import json

        return json.dumps(
            {
                "type": "plan",
                "goal": f"Check shipping status for {order_id}",
                "steps": [
                    {
                        "description": "Look up order status",
                        "tool": "lookup_order",
                        "arguments": {"order_id": order_id},
                    }
                ],
            }
        )

    @staticmethod
    def _final():
        """构造引用订单查询工具的 mock final。

        Returns:
            符合 Lesson 02 最终响应协议的 JSON 文本。
        """
        import json

        return json.dumps(
            {
                "type": "final",
                "category": "shipping",
                "summary": "The order is shipped.",
                "sources": ["lookup_order"],
            }
        )

    def test_clarifies_before_model_and_injects_contract(self):
        """验证先询问订单号，后续模型请求包含全部契约字段。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [self._plan("ORD-1001"), self._final()]
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=client) as client_factory,
            patch(
                "builtins.input",
                side_effect=["Check shipping status", "ORD-1001"],
            ) as input_mock,
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        client_factory.assert_called_once()
        self.assertIn("A valid order ID is required", stdout.getvalue())
        input_mock.assert_has_calls(
            [call("Task: "), call("Order ID (for example ORD-1001): ")]
        )
        first_request = client.complete.call_args_list[0].args[0]
        user_content = next(
            message["content"]
            for message in first_request
            if message["role"] == "user"
            and message["content"].startswith("Task contract:")
        )
        self.assertIn('"goal"', user_content)
        self.assertIn('"constraints"', user_content)
        self.assertIn('"assumptions"', user_content)
        self.assertIn('"success_criteria"', user_content)
        self.assertIn("ORD-1001", user_content)
        self.assertNotIn("Invalid task contract", stderr.getvalue())

    def test_does_not_create_model_client_when_clarification_is_invalid(self):
        """验证澄清回答仍无合法订单号时不调用模型。"""
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient") as client_factory,
            patch("builtins.input", side_effect=["Check shipping status", "unknown"]),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 2)
        client_factory.assert_not_called()
        self.assertIn("complete task contract", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()