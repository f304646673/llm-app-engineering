import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from app.model import ModelClient
from app.task import (
    ClarificationRequest,
    IntakeInputError,
    IntakeLimitError,
    IntakeProtocolError,
    TaskContract,
    TaskContractBuilder,
    TaskIntake,
    UnsupportedTask,
    UnsupportedTaskError,
)
from app.tools import ToolRegistry
from main import main


def _intake_clarify(question="Which order should I check?", missing_field="order_id"):
    """构造请求缺少订单号时的 intake 响应。

    Args:
        question: 模型生成的澄清问题。
        missing_field: 被识别为缺失的必需字段。

    Returns:
        符合 clarify 协议的 JSON 文本。
    """
    import json

    return json.dumps(
        {
            "status": "clarify",
            "goal": "Check shipping status",
            "tools": ["lookup_order"],
            "known_information": {},
            "assumptions": [],
            "missing_field": missing_field,
            "question": question,
        }
    )


def _intake_ready(order_id="ORD-1001"):
    """构造订单号已齐备的 intake 响应。

    Args:
        order_id: 当前请求中已知的订单号。

    Returns:
        符合 ready 协议的 JSON 文本。
    """
    import json

    return json.dumps(
        {
            "status": "ready",
            "goal": f"Check shipping status for {order_id}",
            "tools": ["lookup_order"],
            "known_information": {"order_id": order_id},
            "assumptions": ["The user wants the current shipping status."],
        }
    )


class TaskContractBuilderTests(unittest.TestCase):
    """验证 intake 协议、工具约束和任务契约字段。"""

    def setUp(self):
        """初始化契约解析器及注册工具输入输出契约。"""
        self.builder = TaskContractBuilder()
        self.tool_contracts = ToolRegistry().task_contracts()

    def test_parses_model_generated_missing_input_and_question(self):
        """验证缺项及澄清问题来自 intake 响应而非固定模板。"""
        outcome = self.builder.build(
            _intake_clarify("What is the order number?"),
            self.tool_contracts,
            "Check shipping status",
        )

        self.assertIsInstance(outcome, ClarificationRequest)
        self.assertEqual(outcome.missing_field, "order_id")
        self.assertEqual(outcome.question, "What is the order number?")

    def test_builds_contract_after_required_input_is_provided(self):
        """验证 ready 响应生成包含稳定约束和成功条件的契约。"""
        contract = self.builder.build(
            _intake_ready(), self.tool_contracts, "Check shipping status ORD-1001"
        )

        self.assertIsInstance(contract, TaskContract)
        self.assertIn("Check shipping status", contract.goal)
        self.assertIn("lookup_order", contract.tools)
        self.assertEqual(contract.known_information["order_id"], "ORD-1001")
        self.assertTrue(contract.constraints)
        self.assertTrue(any("sources" in item for item in contract.success_criteria))
        prompt = contract.to_prompt()
        self.assertIn('"constraints"', prompt)
        self.assertIn('"success_criteria"', prompt)

    def test_rejects_ready_when_required_input_is_missing(self):
        """验证模型不能把缺少必需参数的任务标记为 ready。"""
        payload = _intake_ready()
        import json

        payload = json.loads(payload)
        payload["known_information"] = {}
        with self.assertRaisesRegex(IntakeProtocolError, "missing required input"):
            self.builder.build(
                json.dumps(payload), self.tool_contracts, "Check shipping status"
            )

    def test_rejects_unknown_tool_and_invalid_identifier(self):
        """验证未知工具和不符合注册格式的订单号均被拒绝。"""
        import json

        payload = json.loads(_intake_ready())
        payload["tools"] = ["guess_order"]
        with self.assertRaisesRegex(IntakeProtocolError, "unknown tools"):
            self.builder.build(
                json.dumps(payload), self.tool_contracts, "Check ORD-1001"
            )

        payload["tools"] = ["lookup_order"]
        payload["known_information"] = {"order_id": "ORDER-1"}
        with self.assertRaisesRegex(IntakeProtocolError, "does not match"):
            self.builder.build(json.dumps(payload), self.tool_contracts, "Check ORDER-1")

    def test_rejects_model_inventing_a_plausible_order_id(self):
        """验证格式正确但用户未提供的订单号不能形成 ready 契约。"""
        with self.assertRaisesRegex(IntakeProtocolError, "not provided by the user"):
            self.builder.build(
                _intake_ready("ORD-1001"),
                self.tool_contracts,
                "Check shipping status",
            )

    def test_prior_tool_output_satisfies_a_later_tool_input(self):
        """验证订单工具输出的 tracking number 无需再向用户询问。"""
        import json

        response = json.dumps(
            {
                "status": "ready",
                "goal": "Check shipping status",
                "tools": ["lookup_order", "lookup_shipment"],
                "known_information": {"order_id": "ORD-1001"},
                "assumptions": [],
            }
        )
        contract = self.builder.build(
            response, self.tool_contracts, "Check shipping status ORD-1001"
        )

        self.assertIsInstance(contract, TaskContract)
        self.assertEqual(contract.tools, ("lookup_order", "lookup_shipment"))

    def test_parses_unsupported_response_and_rejects_malformed_json(self):
        """验证不支持任务不会变成契约且畸形 JSON 会明确失败。"""
        import json

        unsupported = self.builder.build(
            json.dumps({"status": "unsupported", "reason": "No matching tool."}),
            self.tool_contracts,
            "Explain a policy",
        )
        self.assertIsInstance(unsupported, UnsupportedTask)
        with self.assertRaises(IntakeProtocolError):
            self.builder.build("not json", self.tool_contracts, "Check shipping")


class TaskContractFlowTests(unittest.TestCase):
    """验证模型驱动的 intake 控制父课规划流程。"""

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

    def test_dynamic_clarification_precedes_planning_and_injects_contract(self):
        """验证模型问题和用户回答进入 intake，ready 后规划上下文含完整契约。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _intake_clarify("Which order number should I check?"),
            _intake_ready(),
            self._plan("ORD-1001"),
            self._final(),
        ]
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=client) as client_factory,
            patch("builtins.input", side_effect=["Check shipping status", "ORD-1001"]),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        client_factory.assert_called_once()
        output = stdout.getvalue()
        self.assertIn("Which order number should I check?", output)
        self.assertIn("任务契约已校验完成", output)
        self.assertEqual(client.complete.call_count, 4)
        first_intake = client.complete.call_args_list[0].args[0]
        self.assertIn("lookup_order", first_intake[0]["content"])
        self.assertIn('"required_inputs"', first_intake[0]["content"])
        second_intake = client.complete.call_args_list[1].args[0]
        self.assertIn("ORD-1001", second_intake[-1]["content"])
        self.assertIn("Which order number should I check?", second_intake[-1]["content"])
        planning_request = client.complete.call_args_list[2].args[0]
        user_content = next(
            message["content"]
            for message in planning_request
            if message["role"] == "user"
            and message["content"].startswith("Task contract:")
        )
        self.assertIn('"goal"', user_content)
        self.assertIn('"constraints"', user_content)
        self.assertIn('"assumptions"', user_content)
        self.assertIn('"success_criteria"', user_content)
        self.assertIn('"order_id": "ORD-1001"', user_content)
        self.assertNotIn("Invalid task contract", stderr.getvalue())

    def test_ready_task_skips_clarification(self):
        """验证请求已有必需订单信息时 intake 直接进入规划。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _intake_ready(),
            self._plan("ORD-1001"),
            self._final(),
        ]
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=client),
            patch("builtins.input", return_value="Check ORD-1001 shipping status") as input_mock,
            redirect_stdout(StringIO()),
            redirect_stderr(StringIO()),
        ):
            result = main()

        self.assertEqual(result, 0)
        input_mock.assert_called_once_with("Task: ")

    def test_unsupported_task_does_not_start_planning(self):
        """验证模型判定工具目录不支持时不调用规划器。"""
        stdout = StringIO()
        stderr = StringIO()
        client = Mock(spec=ModelClient)
        client.complete.return_value = '{"status":"unsupported","reason":"No tool can do that."}'
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=client),
            patch("main.PlanningAgent") as planning_agent,
            patch("builtins.input", return_value="Explain store policy"),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 2)
        planning_agent.assert_not_called()
        self.assertIn("No tool can do that.", stderr.getvalue())

    def test_empty_answer_and_clarification_limit_stop_before_planning(self):
        """验证空回答和超过澄清上限均不会启动规划器。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = _intake_clarify()
        with self.assertRaises(IntakeInputError):
            TaskIntake().collect(client, "Check shipping status", ToolRegistry(), lambda _: " ")

        client.complete.return_value = _intake_clarify()
        with self.assertRaises(IntakeLimitError):
            TaskIntake(max_clarifications=0).collect(
                client, "Check shipping status", ToolRegistry(), lambda _: "ORD-1001"
            )


if __name__ == "__main__":
    unittest.main()