import json
import unittest
from unittest.mock import Mock

from app.loop import AgentLoop, ToolLoopError
from app.model import ModelClient
from app.tools import ToolRegistry


def _tool_request(name, arguments):
    """构造工具循环测试使用的模型请求。

    Args:
        name: 注册工具名称。
        arguments: 当前调用参数。

    Returns:
        符合 tool_call 协议的 JSON 文本。
    """
    return json.dumps({"type": "tool_call", "name": name, "arguments": arguments})


def _final(summary):
    """构造工具循环测试使用的结构化最终响应。

    Args:
        summary: 模型返回的客服摘要。

    Returns:
        符合 final 协议的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "final",
            "category": "shipping",
            "summary": summary,
            "sources": [],
        }
    )


class AgentLoopTests(unittest.TestCase):
    """验证 Skill 上下文进入 Lesson 04 有界工具循环。"""

    def test_runs_dependent_tools_using_the_previous_observation(self):
        """验证订单结果进入后续请求并用于配送工具参数。"""
        client = Mock(spec=ModelClient)
        requests = []
        responses = [
            _tool_request("lookup_order", {"order_id": "ORD-1001"}),
            _tool_request("lookup_shipment", {"tracking_number": "TRK-1001"}),
            _final("ORD-1001 is in transit."),
        ]

        def complete(messages):
            """记录上下文并返回预设动作。"""
            requests.append([dict(message) for message in messages])
            return responses.pop(0)

        client.complete.side_effect = complete
        initial_messages = [
            {"role": "system", "content": "Use the selected Skill."},
            {"role": "user", "content": "Find shipping status for ORD-1001"},
        ]

        result = AgentLoop(max_steps=3).run(
            client,
            initial_messages,
            ToolRegistry(),
        )

        self.assertEqual(result.model_steps, 3)
        self.assertEqual(
            [execution.name for execution in result.tool_executions],
            ["lookup_order", "lookup_shipment"],
        )
        self.assertIn("Use the selected Skill.", requests[0][0]["content"])
        self.assertIn("Tool result for lookup_order", str(requests[1]))
        self.assertIn('"tracking_number": "TRK-1001"', str(requests[1]))
        self.assertEqual(result.response.summary, "ORD-1001 is in transit.")

    def test_rejects_tool_call_at_the_step_limit(self):
        """验证到达模型决策上限时不执行最后一个工具请求。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = _tool_request(
            "lookup_order", {"order_id": "ORD-1001"}
        )
        registry = Mock(wraps=ToolRegistry())

        with self.assertRaises(ToolLoopError):
            AgentLoop(max_steps=1).run(
                client,
                [{"role": "user", "content": "Find ORD-1001"}],
                registry,
            )

        registry.execute.assert_not_called()
        self.assertEqual(client.complete.call_count, 1)


if __name__ == "__main__":
    unittest.main()