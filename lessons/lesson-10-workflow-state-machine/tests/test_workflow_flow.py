import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from app.config import Settings
from app.memory import LongTermMemoryStore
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


def _final_response(summary):
    """构造客服主流程使用的结构化最终答复。

    Args:
        summary: 要返回的摘要。

    Returns:
        符合 SupportResponse 契约的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "final",
            "category": "refund",
            "summary": summary,
            "sources": [],
        }
    )


class RefundWorkflowFlowTests(unittest.TestCase):
    """验证退款 Workflow 与 CLI、Loop 和 Session 历史的集成。"""

    def test_cli_shows_deterministic_decision_and_remembers_summary(self):
        """验证批准路径可见且其摘要进入同 Session 的后续请求。"""
        settings = Settings("test-key", "https://example.test/v1", "test-model")
        model_client = Mock()
        model_client.complete.side_effect = [
            _tool_request("ORD-1002"),
            _final_response("Order facts were collected."),
            _final_response("The refund workflow approved the request."),
        ]
        stdout = StringIO()
        stderr = StringIO()
        with tempfile.TemporaryDirectory() as directory:
            memory_store = LongTermMemoryStore(Path(directory) / "memory.json")
            with (
                patch("main.Settings.from_env", return_value=settings),
                patch("main.ModelClient", return_value=model_client),
                patch("main.LongTermMemoryStore", return_value=memory_store),
                patch(
                    "main.RefundWorkflow",
                    return_value=RefundWorkflow(as_of=date(2026, 12, 14)),
                ),
                patch(
                    "builtins.input",
                    side_effect=[
                        "customer-a",
                        "/refund ORD-1002 yes",
                        "What happened with my refund?",
                        "/quit",
                    ],
                ),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                result = main()

        self.assertEqual(result, 0)
        output = stdout.getvalue()
        self.assertIn("退款状态转移 pending -> investigating", output)
        self.assertIn("退款状态转移 investigating -> evaluating", output)
        self.assertIn("退款状态转移 evaluating -> approved", output)
        self.assertNotIn("Workflow: pending ->", output)
        self.assertIn("Refund decision: APPROVED", output)
        self.assertIn("The unused item was delivered within the 30-day", output)
        self.assertNotIn("Refund workflow failed", stderr.getvalue())
        follow_up = model_client.complete.call_args_list[2].args[0]
        self.assertIn("Refund approved:", follow_up[-2]["content"])


if __name__ == "__main__":
    unittest.main()