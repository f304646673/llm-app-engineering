import json
import unittest
from unittest.mock import Mock

from app.model import ModelClient
from app.output import SupportResponse
from app.review import HumanReviewGate
from app.tools import (
    ToolCallRejected,
    ToolExecutionError,
    ToolProtocolError,
    ToolRegistry,
    complete_with_one_tool,
    parse_model_action,
)


class ToolProtocolTests(unittest.TestCase):
    """验证工具请求与最终答复遵守明确的数据契约。"""

    def test_parses_tool_call_and_legacy_final_response(self):
        """验证工具调用可解析且 Lesson 02 的最终结构保持兼容。"""
        tool_call = parse_model_action(
            json.dumps(
                {
                    "type": "tool_call",
                    "name": "lookup_order",
                    "arguments": {"order_id": "ORD-1001"},
                }
            )
        )
        final = parse_model_action(
            json.dumps(
                {
                    "category": "shipping",
                    "summary": "The order has shipped.",
                    "sources": [],
                }
            )
        )

        self.assertEqual(tool_call.name, "lookup_order")
        self.assertIsInstance(final, SupportResponse)
        self.assertEqual(final.category, "shipping")

    def test_rejects_malformed_tool_calls(self):
        """验证缺少参数或额外字段的工具请求不会被接受。"""
        invalid_actions = [
            {"type": "tool_call", "name": "lookup_order", "arguments": []},
            {
                "type": "tool_call",
                "name": "lookup_order",
                "arguments": {"order_id": "ORD-1001"},
                "extra": True,
            },
        ]
        for action in invalid_actions:
            with self.subTest(action=action):
                with self.assertRaises(ToolProtocolError):
                    parse_model_action(json.dumps(action))


class ToolRegistryTests(unittest.TestCase):
    """验证工具注册表只执行已知且参数正确的本地工具。"""

    def test_returns_known_order_or_not_found_result(self):
        """验证已知订单返回记录，格式有效但不存在的订单明确未找到。"""
        registry = ToolRegistry()

        result = registry.execute("lookup_order", {"order_id": "ORD-1001"})
        missing = registry.execute("lookup_order", {"order_id": "ORD-9999"})

        self.assertEqual(result["status"], "shipped")
        self.assertTrue(result["found"])
        self.assertEqual(missing, {"order_id": "ORD-9999", "found": False})

    def test_rejects_unknown_tool_and_invalid_arguments(self):
        """验证未知工具、非法订单号和未声明参数均被拒绝。"""
        registry = ToolRegistry()
        invalid_calls = [
            ("delete_order", {"order_id": "ORD-1001"}),
            ("lookup_order", {"order_id": "../../etc/passwd"}),
            ("lookup_order", {"order_id": "ORD-1001", "extra": "value"}),
        ]
        for name, arguments in invalid_calls:
            with self.subTest(name=name, arguments=arguments):
                with self.assertRaises(ToolExecutionError):
                    registry.execute(name, arguments)


class SingleToolRunnerTests(unittest.TestCase):
    """验证单次工具执行、结果回传及调用次数上限。"""

    def test_executes_one_tool_and_returns_validated_final_response(self):
        """验证工具结果进入第二次模型请求并得到最终结构化答复。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            json.dumps(
                {
                    "type": "tool_call",
                    "name": "lookup_order",
                    "arguments": {"order_id": "ORD-1001"},
                }
            ),
            json.dumps(
                {
                    "type": "final",
                    "category": "shipping",
                    "summary": "Order ORD-1001 has shipped.",
                    "sources": [],
                }
            ),
        ]
        messages = [{"role": "user", "content": "Where is ORD-1001?"}]

        response, executions = complete_with_one_tool(
            client, messages, ToolRegistry()
        )

        self.assertEqual(client.complete.call_count, 2)
        self.assertEqual(executions[0].name, "lookup_order")
        self.assertEqual(executions[0].result["status"], "shipped")
        self.assertIn("Tool result for lookup_order", client.complete.call_args_list[1].args[0][-1]["content"])
        self.assertEqual(response.summary, "Order ORD-1001 has shipped.")

    def test_does_not_execute_a_second_tool_call(self):
        """验证工具结果后模型再次请求工具时立即终止。"""
        client = Mock(spec=ModelClient)
        tool_call = json.dumps(
            {
                "type": "tool_call",
                "name": "lookup_order",
                "arguments": {"order_id": "ORD-1001"},
            }
        )
        client.complete.side_effect = [tool_call, tool_call]

        with self.assertRaisesRegex(ToolProtocolError, "only one tool call"):
            complete_with_one_tool(
                client,
                [{"role": "user", "content": "Where is ORD-1001?"}],
                ToolRegistry(),
            )
        self.assertEqual(client.complete.call_count, 2)

    def test_reject_stops_before_registry_and_second_model_request(self):
        """验证拒绝发生在工具执行前且不会再调用模型。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = json.dumps(
            {
                "type": "tool_call",
                "name": "lookup_order",
                "arguments": {"order_id": "ORD-1001"},
            }
        )
        registry = Mock(spec=ToolRegistry)
        reviewer = Mock(return_value=None)

        with self.assertRaises(ToolCallRejected):
            complete_with_one_tool(
                client,
                [{"role": "user", "content": "Where is ORD-1001?"}],
                registry,
                reviewer,
            )

        reviewer.assert_called_once()
        registry.execute.assert_not_called()
        self.assertEqual(client.complete.call_count, 1)

    def test_modified_arguments_still_pass_through_registry_validation(self):
        """验证审核修改不能绕过工具注册表参数校验。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = json.dumps(
            {
                "type": "tool_call",
                "name": "lookup_order",
                "arguments": {"order_id": "ORD-1001"},
            }
        )
        registry = ToolRegistry()
        gate = HumanReviewGate()
        request = parse_model_action(client.complete.return_value)
        reviewed_request = gate.decide(
            request, "modify", {"order_id": "../../invalid"}
        )

        with self.assertRaises(ToolExecutionError):
            complete_with_one_tool(
                client,
                [{"role": "user", "content": "Where is ORD-1001?"}],
                registry,
                lambda _: reviewed_request,
            )

        self.assertEqual(client.complete.call_count, 1)

    def test_final_response_does_not_invoke_reviewer(self):
        """验证模型直接答复时不要求人工审核。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = json.dumps(
            {
                "type": "final",
                "category": "general",
                "summary": "No tool is needed.",
                "sources": [],
            }
        )
        reviewer = Mock(side_effect=AssertionError("review must not be requested"))

        response, executions = complete_with_one_tool(
            client,
            [{"role": "user", "content": "Say hello."}],
            ToolRegistry(),
            reviewer,
        )

        reviewer.assert_not_called()
        self.assertEqual(executions, [])
        self.assertEqual(response.summary, "No tool is needed.")


if __name__ == "__main__":
    unittest.main()