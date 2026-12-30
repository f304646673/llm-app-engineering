import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from app.model import ModelClient
from main import main


def _tool_request(tool, arguments):
    """构造 Lesson 04 工具循环使用的单工具请求。

    Args:
        tool: 计划执行的工具名称。
        arguments: 当前步骤的参数。

    Returns:
        tool_call 协议 JSON 文本。
    """
    return json.dumps(
        {
            "type": "tool_call",
            "name": tool,
            "arguments": arguments,
        }
    )


def _final():
    """构造引用两个成功工具的 final 响应。

    Returns:
        final 协议 JSON 文本。
    """
    return json.dumps(
        {
            "type": "final",
            "category": "shipping",
            "summary": "Order ORD-1001 is in transit.",
            "sources": ["lookup_order", "lookup_shipment"],
        }
    )


class SkillFlowTests(unittest.TestCase):
    """验证 Skill 选择、按需加载和有界工具循环组成完整流程。"""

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

    def test_selected_skill_changes_context_and_uses_actual_observation(self):
        """验证所选 Skill 进入工具循环，并由实际订单观察驱动后续调用。"""
        client = Mock(spec=ModelClient)
        responses = [
            '{"skill":"shipping-status"}',
            _tool_request("lookup_order", {"order_id": "ORD-1001"}),
            _tool_request("lookup_shipment", {"tracking_number": "TRK-1001"}),
            _final(),
        ]
        requests = []

        def complete(messages):
            """保存本轮请求快照并返回预设模型响应。"""
            requests.append([dict(message) for message in messages])
            return responses.pop(0)

        client.complete.side_effect = complete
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
        self.assertEqual(len(requests), 4)
        selection_payload = json.loads(requests[0][1]["content"])
        self.assertEqual(set(selection_payload), {"task", "skills"})
        self.assertEqual(set(selection_payload["skills"][0]), {"name", "description"})
        self.assertNotIn("Shipping status workflow", str(requests[0]))
        self.assertNotIn("in_transit means", str(requests[0]))

        first_plan = requests[1]
        first_context = first_plan[0]["content"]
        self.assertIn("Shipping status workflow", first_context)
        self.assertIn("`in_transit` means the carrier", first_context)
        second_plan = requests[2]
        self.assertIn("Tool result for lookup_order", str(second_plan))
        self.assertIn('"tracking_number": "TRK-1001"', str(second_plan))
        self.assertNotIn("Tool result for lookup_shipment", str(second_plan))
        self.assertIn("Selected Skill: shipping-status", stdout.getvalue())
        self.assertIn("Sources: lookup_order, lookup_shipment", stdout.getvalue())
        self.assertNotIn("Agent loop failed", stderr.getvalue())

    def test_unknown_skill_stops_before_loop(self):
        """验证模型选择目录外 Skill 后不加载资源或执行工具。"""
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

    def test_null_skill_keeps_base_tool_workflow(self):
        """验证不选择 Skill 时仍可使用基础逐步工具流程。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            '{"skill":null}',
            _tool_request("lookup_order", {"order_id": "ORD-1001"}),
            _tool_request("lookup_shipment", {"tracking_number": "TRK-1001"}),
            _final(),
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
        self.assertEqual(client.complete.call_count, 4)
        self.assertNotIn(
            "Shipping status workflow",
            client.complete.call_args_list[1].args[0][0]["content"],
        )
        self.assertIn("Selected Skill: None", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()