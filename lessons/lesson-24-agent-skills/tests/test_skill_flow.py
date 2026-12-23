import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from app.model import ModelClient
from main import main


def plan_response():
    """构造查询订单并按真实物流单号查询配送的模型计划。"""
    return json.dumps(
        {
            "type": "plan",
            "goal": "Find shipping status for ORD-1001",
            "steps": [
                {
                    "description": "Look up order and tracking number",
                    "tool": "lookup_order",
                    "arguments": {"order_id": "ORD-1001"},
                },
                {
                    "description": "Look up the shipment returned by the order",
                    "tool": "lookup_shipment",
                    "arguments": {
                        "tracking_number": {
                            "$from_tool": {
                                "tool": "lookup_order",
                                "field": "tracking_number",
                            }
                        }
                    },
                },
            ],
        }
    )


def final_response():
    """构造引用两个成功工具的 final 响应。"""
    return json.dumps(
        {
            "type": "final",
            "category": "shipping",
            "summary": "Order ORD-1001 is in transit.",
            "sources": ["lookup_order", "lookup_shipment"],
        }
    )


class SkillFlowTests(unittest.TestCase):
    """验证 Skill 选择、按需加载和父课工具规划组成完整 CLI 流程。"""

    def test_cli_eof_returns_input_error_without_model_request(self):
        """验证 stdin 关闭时返回输入错误且不创建模型客户端。"""
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test-key", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient") as model_client,
            patch("builtins.input", side_effect=EOFError),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 2)
        self.assertIn("Please enter a task.", stderr.getvalue())
        model_client.assert_not_called()

    def test_selected_skill_changes_planning_context_and_tool_flow(self):
        """验证选择请求只含目录元数据，后续计划使用已加载 Skill 完成工具流程。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            '{"skill":"shipping-status"}',
            plan_response(),
            final_response(),
        ]
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test-key", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=client),
            patch("builtins.input", return_value="Find shipping status for ORD-1001"),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        self.assertEqual(client.complete.call_count, 3)
        selection_messages = client.complete.call_args_list[0].args[0]
        selection_payload = json.loads(selection_messages[1]["content"])
        self.assertEqual(set(selection_payload), {"task", "skills"})
        self.assertEqual(
            set(selection_payload["skills"][0]), {"name", "description"}
        )
        self.assertNotIn("Shipping status workflow", str(selection_messages))
        self.assertNotIn("in_transit means", str(selection_messages))

        planning_messages = client.complete.call_args_list[1].args[0]
        planning_context = planning_messages[0]["content"]
        self.assertIn("Shipping status workflow", planning_context)
        self.assertIn("`in_transit` means the carrier", planning_context)
        self.assertIn("Selected Skill: shipping-status", planning_context)
        self.assertIn("tracking_number", str(planning_messages))
        self.assertIn("TRK-1001", stdout.getvalue())
        self.assertIn("Selected Skill: shipping-status", stdout.getvalue())
        self.assertIn("Sources: lookup_order, lookup_shipment", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")

    def test_unknown_skill_stops_before_planning(self):
        """验证模型选择目录外 Skill 后不加载资源或调用规划器。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = '{"skill":"not-in-catalog"}'
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test-key", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=client),
            patch("builtins.input", return_value="Find shipping status for ORD-1001"),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 1)
        self.assertEqual(client.complete.call_count, 1)
        self.assertIn("unknown Skill", stderr.getvalue())
        self.assertNotIn("lookup_order", stdout.getvalue())

    def test_null_skill_selection_keeps_base_tool_workflow(self):
        """验证模型不选 Skill 时仍可以由 Lesson 15 工具规划流程完成任务。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            '{"skill":null}',
            plan_response(),
            final_response(),
        ]
        stdout = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test-key", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=client),
            patch("builtins.input", return_value="Find shipping status for ORD-1001"),
            redirect_stdout(stdout),
            redirect_stderr(StringIO()),
        ):
            result = main()

        self.assertEqual(result, 0)
        planning_messages = client.complete.call_args_list[1].args[0]
        planning_context = planning_messages[0]["content"]
        self.assertNotIn("Shipping status workflow", planning_context)
        self.assertEqual(client.complete.call_count, 3)
        self.assertIn("Selected Skill: None", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()