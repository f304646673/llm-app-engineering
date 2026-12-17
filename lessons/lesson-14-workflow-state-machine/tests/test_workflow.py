import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import date
from unittest.mock import Mock

from app.loop import ToolLoopError
from app.tools import ToolRegistry
from app.workflow import (
    MissingOrderResultError,
    RefundState,
    RefundStateMachine,
    RefundWorkflow,
    WorkflowTransitionError,
)


def _tool_request(order_id):
    """构造订单调查所需的模型工具请求。

    Args:
        order_id: 要查询的订单编号。

    Returns:
        符合课程工具协议的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "tool_call",
            "name": "lookup_order",
            "arguments": {"order_id": order_id},
        }
    )


def _final_response():
    """构造调查阶段使用的结构化模型最终答复。

    Returns:
        符合 SupportResponse 契约的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "final",
            "category": "refund",
            "summary": "The order facts were retrieved for policy evaluation.",
            "sources": [],
        }
    )


class RefundWorkflowTests(unittest.TestCase):
    """验证退款状态机和基于订单事实的确定性政策。"""

    def test_approves_recent_delivered_unused_order(self):
        """验证近期送达且未使用的订单按完整状态路径获批。"""
        client = Mock()
        client.complete.side_effect = [_tool_request("ORD-1002"), _final_response()]
        workflow = RefundWorkflow(as_of=date(2026, 12, 14))

        decision = workflow.run(client, ToolRegistry(), "ORD-1002", True)

        self.assertTrue(decision.approved)
        self.assertEqual(decision.state, RefundState.APPROVED)
        self.assertEqual(
            decision.state_history,
            (
                RefundState.PENDING,
                RefundState.INVESTIGATING,
                RefundState.EVALUATING,
                RefundState.APPROVED,
            ),
        )
        self.assertEqual(decision.model_steps, 2)

    def test_rejects_each_policy_failure_with_a_reason(self):
        """验证使用状态、订单状态、送达日期和查无订单均会被拒绝。"""
        cases = [
            ("ORD-1002", False, None, "item has been used"),
            ("ORD-1001", True, None, "not been delivered"),
            ("ORD-9999", True, None, "not found"),
            ("ORD-1002", True, "2026-10-01", "more than 30 days"),
        ]
        for order_id, item_unused, delivered_at, expected_reason in cases:
            with self.subTest(order_id=order_id, expected_reason=expected_reason):
                registry = ToolRegistry()
                if delivered_at is not None:
                    registry._orders["ORD-1002"]["delivered_at"] = delivered_at
                client = Mock()
                client.complete.side_effect = [
                    _tool_request(order_id),
                    _final_response(),
                ]
                decision = RefundWorkflow(
                    as_of=date(2026, 12, 14)
                ).run(client, registry, order_id, item_unused)

                self.assertFalse(decision.approved)
                self.assertEqual(decision.state, RefundState.REJECTED)
                self.assertIn(expected_reason, decision.reason)

    def test_rejects_illegal_state_transition(self):
        """验证状态机不能跳过 investigating 或反向转移。"""
        machine = RefundStateMachine()
        output = io.StringIO()

        with redirect_stdout(output):
            with self.assertRaises(WorkflowTransitionError):
                machine.transition(RefundState.EVALUATING)
            machine.transition(RefundState.INVESTIGATING)
            with self.assertRaises(WorkflowTransitionError):
                machine.transition(RefundState.PENDING)

        log_output = output.getvalue()
        self.assertIn(
            "退款状态转移失败 pending（待处理） -> evaluating（按退款规则审核）",
            log_output,
        )
        self.assertIn(
            "退款状态转移 pending（待处理） -> investigating（调查订单）",
            log_output,
        )
        first_failure = log_output.index("pending（待处理） -> evaluating")
        valid_transition = log_output.index("pending（待处理） -> investigating")
        second_failure = log_output.index("investigating（调查订单） -> pending")
        self.assertLess(
            first_failure,
            valid_transition,
        )
        self.assertLess(
            valid_transition,
            second_failure,
        )

    def test_looks_up_order_when_model_returns_final_without_tool_call(self):
        """验证模型跳过工具请求时仍由白名单读取权威订单事实。"""
        client = Mock()
        client.complete.return_value = json.dumps(
            {
                "category": "refund_investigation",
                "summary": (
                    "The order was delivered on 2025-07-18 and is non-returnable."
                ),
                "sources": ["lookup_order"],
            }
        )

        decision = RefundWorkflow(as_of=date(2026, 12, 14)).run(
            client, ToolRegistry(), "ORD-1002", True
        )

        self.assertTrue(decision.approved)
        self.assertEqual(decision.state, RefundState.APPROVED)
        self.assertEqual(decision.model_steps, 1)
        client.complete.assert_called_once()
        sent_messages = client.complete.call_args.args[0]
        self.assertIn('"type":"tool_call"', sent_messages[0]["content"])
        self.assertIn("ORD-1002", sent_messages[1]["content"])

    def test_rejects_order_result_for_a_different_order(self):
        """验证模型不能用其他订单的事实审批当前申请。"""
        client = Mock()
        client.complete.side_effect = [
            _tool_request("ORD-1001"),
            _final_response(),
        ]

        with self.assertRaisesRegex(MissingOrderResultError, "different order"):
            RefundWorkflow().run(client, ToolRegistry(), "ORD-1002", True)

    def test_propagates_loop_step_limit(self):
        """验证调查阶段达到 Loop 上限时不会产生退款决定。"""
        client = Mock()
        client.complete.return_value = _tool_request("ORD-1002")

        with self.assertRaises(ToolLoopError):
            RefundWorkflow(max_steps=1).run(
                client, ToolRegistry(), "ORD-1002", True
            )
        self.assertEqual(client.complete.call_count, 1)

    def test_rejects_non_boolean_item_usage(self):
        """验证商品使用状态必须明确提供为布尔值。"""
        with self.assertRaises(ValueError):
            RefundWorkflow().run(Mock(), ToolRegistry(), "ORD-1002", "yes")


if __name__ == "__main__":
    unittest.main()