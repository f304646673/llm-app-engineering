import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from app.workflow import RefundWorkflow
from main import main


def _tool_request(order_id):
    """构造主流程使用的订单工具请求。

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
            "summary": "Order facts were collected for policy evaluation.",
            "sources": [],
        }
    )


class RefundWorkflowFlowTests(unittest.TestCase):
    """验证单次 CLI 请求组合调查 Loop 与确定性退款状态机。"""

    def test_cli_shows_deterministic_decision_and_state_path(self):
        """验证批准路径、状态轨迹和规则原因均对用户可见。"""
        model_client = Mock()
        model_client.complete.side_effect = [
            _tool_request("ORD-1002"),
            _final_response(),
        ]
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test-key", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=model_client),
            patch(
                "main.RefundWorkflow",
                return_value=RefundWorkflow(as_of=date(2026, 12, 14)),
            ),
            patch("builtins.input", side_effect=["ORD-1002", "yes"]),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        output = stdout.getvalue()
        self.assertIn("pending（待处理） -> investigating（调查订单）", output)
        self.assertIn("investigating（调查订单） -> evaluating（按退款规则审核）", output)
        self.assertIn("evaluating（按退款规则审核） -> approved（已批准）", output)
        self.assertIn("Refund decision: APPROVED", output)
        self.assertIn(
            "State path: pending（待处理） -> investigating（调查订单） -> "
            "evaluating（按退款规则审核） -> approved（已批准）",
            output,
        )
        self.assertIn("The unused item was delivered within the 30-day", output)
        self.assertIn("Investigation model steps: 2", output)
        self.assertNotIn("Refund workflow failed", stderr.getvalue())
        self.assertEqual(model_client.complete.call_count, 2)


if __name__ == "__main__":
    unittest.main()