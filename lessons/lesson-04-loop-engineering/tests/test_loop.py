import json
import unittest
from unittest.mock import Mock

from app.loop import AgentLoop, ToolLoopError
from app.model import ModelClient
from app.tools import ToolRegistry


def _tool_request(name, arguments):
    """将工具请求转换为测试使用的 JSON 文本。

    Args:
        name: 工具名称。
        arguments: 工具参数对象。

    Returns:
        模型工具请求 JSON。
    """
    return json.dumps({"type": "tool_call", "name": name, "arguments": arguments})


class AgentLoopTests(unittest.TestCase):
    """验证循环中的工具结果回传与决策步数限制。"""

    def test_runs_order_then_shipment_then_final(self):
        """验证每轮工具结果进入下一轮并在最终响应时退出。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _tool_request("lookup_order", {"order_id": "ORD-1001"}),
            _tool_request("lookup_shipment", {"tracking_number": "TRK-1001"}),
            json.dumps(
                {
                    "type": "final",
                    "category": "shipping",
                    "summary": "The order is in transit.",
                    "sources": [],
                }
            ),
        ]

        result = AgentLoop(max_steps=3).run(
            client,
            [{"role": "user", "content": "Track ORD-1001"}],
            ToolRegistry(),
        )

        self.assertEqual(result.model_steps, 3)
        self.assertEqual(
            [execution.name for execution in result.tool_executions],
            ["lookup_order", "lookup_shipment"],
        )
        second_request = client.complete.call_args_list[1].args[0]
        third_request = client.complete.call_args_list[2].args[0]
        self.assertIn("Tool result for lookup_order", str(second_request))
        self.assertIn("TRK-1001", third_request[-1]["content"])
        self.assertEqual(result.response.summary, "The order is in transit.")

    def test_stops_before_tool_execution_when_last_step_is_a_tool_request(self):
        """验证最后一步仍要求工具时不执行它也不继续请求模型。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _tool_request("lookup_order", {"order_id": "ORD-1001"}),
            _tool_request("lookup_shipment", {"tracking_number": "TRK-1001"}),
        ]
        registry = Mock(wraps=ToolRegistry())

        with self.assertRaises(ToolLoopError):
            AgentLoop(max_steps=2).run(
                client,
                [{"role": "user", "content": "Track ORD-1001"}],
                registry,
            )

        self.assertEqual(client.complete.call_count, 2)
        self.assertEqual(registry.execute.call_count, 1)

    def test_requires_positive_integer_limit(self):
        """验证零、负数和布尔值不能作为最大步数。"""
        for value in (0, -1, True, 2.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    AgentLoop(max_steps=value)


if __name__ == "__main__":
    unittest.main()