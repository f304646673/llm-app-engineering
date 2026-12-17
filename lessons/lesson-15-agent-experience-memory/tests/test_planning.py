import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import Mock, call, patch

from app.console import print_context, print_model_response, print_process
from app.model import ModelClient
from app.output import SupportResponse
from app.planning import (
    PlanProposal,
    PlanningAgent,
    PlanningLoopError,
    PlanningProtocolError,
    parse_planning_action,
)
from app.tools import ToolRegistry


def _plan(goal, description, tool, arguments):
    """构造规划测试使用的模型动作。

    Args:
        goal: 当前计划目标。
        description: 下一步说明。
        tool: 注册工具名称。
        arguments: 工具参数对象。

    Returns:
        符合计划协议的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "plan",
            "goal": goal,
            "steps": [
                {"description": description, "tool": tool, "arguments": arguments}
            ],
        }
    )


def _plan_steps(goal, steps):
    """构造包含多个候选动作的模型计划。

    Args:
        goal: 当前计划目标。
        steps: 按模型原始优先级排列的步骤字典列表。

    Returns:
        符合计划协议的 JSON 文本。
    """
    return json.dumps({"type": "plan", "goal": goal, "steps": steps})


def _final(summary, sources):
    """构造规划测试使用的最终客服响应。

    Args:
        summary: 最终答复摘要。
        sources: 答复引用的工具名称。

    Returns:
        符合结构化输出契约的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "final",
            "category": "shipping",
            "summary": summary,
            "sources": sources,
        }
    )


class ProcessOutputTests(unittest.TestCase):
    """验证流程提示同步显示并与普通输出区分颜色。"""

    def test_process_output_uses_color_and_flushes(self):
        """验证终端流程提示使用专属颜色并在返回前刷新输出。"""
        output_stream = Mock()
        output_stream.isatty.return_value = True

        with patch("app.console.sys.stdout", output_stream):
            print_process("调用工具 lookup_order")

        written_text = "".join(
            call.args[0] for call in output_stream.write.call_args_list
        )
        self.assertIn("\033[35m[流程] 调用工具 lookup_order", written_text)
        self.assertTrue(output_stream.flush.called)

    def test_context_and_response_use_distinct_tty_colors(self):
        """验证 Agent 上下文和模型响应使用不同 TTY 颜色。"""
        output_stream = Mock()
        output_stream.isatty.return_value = True

        with patch("app.console.sys.stdout", output_stream):
            print_context(1, [{"role": "user", "content": "track order"}])
            print_model_response(1, "order found")

        written_text = "".join(
            call.args[0] for call in output_stream.write.call_args_list
        )
        context_position = written_text.index("\033[36m[LLM上下文]")
        response_position = written_text.index("\033[32m[LLM响应]")
        self.assertLess(context_position, response_position)
        self.assertGreaterEqual(output_stream.flush.call_count, 3)

    def test_agent_context_redacts_api_key_in_non_tty_output(self):
        """验证 Agent 展示实际上下文时遮盖凭据且重定向输出无 ANSI。"""
        client = Mock()
        client.settings.api_key = "test-key"
        client.complete.return_value = _final("Done", [])
        output = StringIO()
        agent = PlanningAgent(max_steps=1)

        with redirect_stdout(output):
            agent.run(
                client,
                [{"role": "user", "content": "Use test-key"}],
                ToolRegistry(),
            )

        output_text = output.getvalue()
        self.assertIn('content="Use [REDACTED]"', output_text)
        self.assertNotIn("test-key", output_text)
        self.assertNotIn("\033[", output_text)


class PlanningProtocolTests(unittest.TestCase):
    """验证计划动作字段和最终客服响应的解析边界。"""

    def test_parses_plan_and_final(self):
        """验证计划及既有 final 契约都可解析。"""
        action = parse_planning_action(
            _plan("Track ORD-1001", "Look up order", "lookup_order", {"order_id": "ORD-1001"})
        )
        final = parse_planning_action(
            _final("The order shipped.", ["lookup_order"])
        )

        self.assertIsInstance(action, PlanProposal)
        self.assertEqual(action.steps[0].tool, "lookup_order")
        self.assertIsInstance(final, SupportResponse)

    def test_rejects_empty_or_malformed_plan(self):
        """验证空计划、缺字段和非对象参数均被拒绝。"""
        invalid = [
            {"type": "plan", "goal": "track", "steps": []},
            {
                "type": "plan",
                "goal": "track",
                "steps": [{"description": "lookup", "tool": "lookup_order"}],
            },
            {
                "type": "plan",
                "goal": "track",
                "steps": [
                    {
                        "description": "lookup",
                        "tool": "lookup_order",
                        "arguments": [],
                    }
                ],
            },
        ]
        for payload in invalid:
            with self.subTest(payload=payload):
                with self.assertRaises(PlanningProtocolError):
                    parse_planning_action(json.dumps(payload))


class PlanningAgentTests(unittest.TestCase):
    """验证工具观察能够驱动计划修订并受决策上限约束。"""

    def test_executes_dependent_plan_steps_before_replanning(self):
        """验证有序计划的依赖工具步骤在下一次模型调用前完成。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan_steps(
                "Track ORD-1001",
                [
                    {
                        "description": "Find the order tracking number",
                        "tool": "lookup_order",
                        "arguments": {"order_id": "ORD-1001"},
                    },
                    {
                        "description": "Track the shipment found in the order",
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
            ),
            _final("Order ORD-1001 is in transit.", ["lookup_order", "lookup_shipment"]),
        ]
        registry = Mock(wraps=ToolRegistry())

        result = PlanningAgent().run(
            client,
            [
                {"role": "system", "content": "Plan the task."},
                {"role": "user", "content": "Track ORD-1001"},
            ],
            registry,
        )

        self.assertEqual(result.model_steps, 2)
        self.assertEqual(len(result.plans), 1)
        self.assertEqual(
            [execution.name for execution in result.tool_executions],
            ["lookup_order", "lookup_shipment"],
        )
        self.assertEqual(registry.execute.call_count, 2)
        self.assertEqual(
            registry.execute.call_args_list[1].args,
            ("lookup_shipment", {"tracking_number": "TRK-1001"}),
        )
        second_request = client.complete.call_args_list[1].args[0]
        self.assertIn("Tool result for lookup_order", str(second_request))
        self.assertIn("Tool result for lookup_shipment", str(second_request))
        self.assertNotIn("$from_tool", str(registry.execute.call_args_list[1].args))
        self.assertEqual(result.response.summary, "Order ORD-1001 is in transit.")

    def test_stops_plan_batch_after_tool_error(self):
        """验证批次中工具执行失败后不再调用其余步骤。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan_steps(
                "Track shipment",
                [
                    {
                        "description": "Fail the first tool call",
                        "tool": "unknown_tool",
                        "arguments": {},
                    },
                    {
                        "description": "Look up shipment",
                        "tool": "lookup_shipment",
                        "arguments": {"tracking_number": "TRK-1001"},
                    },
                ],
            ),
            _final("Unable to continue.", []),
        ]
        registry = Mock(wraps=ToolRegistry())

        result = PlanningAgent().run(
            client,
            [{"role": "user", "content": "Track TRK-1001"}],
            registry,
        )

        self.assertEqual(result.model_steps, 2)
        registry.execute.assert_called_once_with("unknown_tool", {})
        self.assertIn(
            "Execution feedback (tool_error",
            client.complete.call_args_list[1].args[0][-1]["content"],
        )

    def test_stops_when_dependency_result_is_missing(self):
        """验证前序工具无可用字段时停止依赖步骤并反馈重规划。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan_steps(
                "Track ORD-9999",
                [
                    {
                        "description": "Look up the order",
                        "tool": "lookup_order",
                        "arguments": {"order_id": "ORD-9999"},
                    },
                    {
                        "description": "Look up its shipment",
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
            ),
            _final("Order not found.", ["lookup_order"]),
        ]
        registry = Mock(wraps=ToolRegistry())

        result = PlanningAgent().run(
            client,
            [{"role": "user", "content": "Track ORD-9999"}],
            registry,
        )

        self.assertEqual([item.name for item in result.tool_executions], ["lookup_order"])
        registry.execute.assert_called_once_with("lookup_order", {"order_id": "ORD-9999"})
        self.assertIn(
            "Execution feedback (plan_binding",
            client.complete.call_args_list[1].args[0][-1]["content"],
        )

    def test_stops_when_dependency_field_is_missing(self):
        """验证工具成功但引用字段缺失时停止依赖步骤并反馈重规划。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan_steps(
                "Track ORD-1001",
                [
                    {
                        "description": "Look up the order",
                        "tool": "lookup_order",
                        "arguments": {"order_id": "ORD-1001"},
                    },
                    {
                        "description": "Look up its shipment",
                        "tool": "lookup_shipment",
                        "arguments": {
                            "tracking_number": {
                                "$from_tool": {
                                    "tool": "lookup_order",
                                    "field": "missing_tracking_number",
                                }
                            }
                        },
                    },
                ],
            ),
            _final("Could not find shipment details.", ["lookup_order"]),
        ]
        registry = Mock(spec=ToolRegistry)
        registry.execute.return_value = {
            "found": True,
            "order_id": "ORD-1001",
        }

        result = PlanningAgent().run(
            client,
            [{"role": "user", "content": "Track ORD-1001"}],
            registry,
        )

        self.assertEqual([item.name for item in result.tool_executions], ["lookup_order"])
        registry.execute.assert_called_once_with("lookup_order", {"order_id": "ORD-1001"})
        self.assertIn(
            "missing field: lookup_order.missing_tracking_number",
            client.complete.call_args_list[1].args[0][-1]["content"],
        )

    def test_experience_preference_changes_executed_tool_order(self):
        """验证同一模型计划会按已验证经验优先选择对应工具步骤。"""
        initial_messages = [
            {"role": "system", "content": "Plan the task."},
            {
                "role": "user",
                "content": "Confirm ORD-1002 shipping status using TRK-1002",
            },
        ]
        first_plan = _plan_steps(
            "Confirm shipment",
            [
                {
                    "description": "Check shipment status",
                    "tool": "lookup_shipment",
                    "arguments": {"tracking_number": "TRK-1002"},
                },
                {
                    "description": "Read order status",
                    "tool": "lookup_order",
                    "arguments": {"order_id": "ORD-1002"},
                },
            ],
        )
        def run_with_preference(preferred_tool_sequence):
            """使用固定模型计划执行一轮任务并返回工具轨迹。"""
            client = Mock(spec=ModelClient)
            client.complete.side_effect = [
                first_plan,
                _final(
                    "Shipment confirmed.", ["lookup_order", "lookup_shipment"]
                ),
            ]
            result = PlanningAgent().run(
                client,
                initial_messages,
                ToolRegistry(),
                preferred_tool_sequence=preferred_tool_sequence,
            )
            return [execution.name for execution in result.tool_executions]

        without_experience = run_with_preference(())
        output = StringIO()
        with redirect_stdout(output):
            with_experience = run_with_preference(
                ["lookup_order", "lookup_shipment"]
            )

        self.assertEqual(without_experience, ["lookup_shipment", "lookup_order"])
        self.assertEqual(with_experience, ["lookup_order", "lookup_shipment"])
        self.assertIn("经验执行偏好", output.getvalue())
        self.assertIn("arguments={'order_id': 'ORD-1002'}", output.getvalue())

    def test_experience_preference_preserves_tool_result_dependencies(self):
        """验证经验顺序不能把依赖工具排到其结果来源之前。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan_steps(
                "Find shipping status for ORD-1001",
                [
                    {
                        "description": "Look up the order",
                        "tool": "lookup_order",
                        "arguments": {"order_id": "ORD-1001"},
                    },
                    {
                        "description": "Look up its shipment",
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
            ),
            _final("Order is in transit.", ["lookup_order", "lookup_shipment"]),
        ]
        registry = Mock(wraps=ToolRegistry())
        output = StringIO()

        with redirect_stdout(output):
            result = PlanningAgent().run(
                client,
                [{"role": "user", "content": "Find ORD-1001 shipping status"}],
                registry,
                preferred_tool_sequence=["lookup_shipment", "lookup_order"],
            )

        self.assertEqual(
            [execution.name for execution in result.tool_executions],
            ["lookup_order", "lookup_shipment"],
        )
        registry.execute.assert_has_calls(
            [
                call("lookup_order", {"order_id": "ORD-1001"}),
                call("lookup_shipment", {"tracking_number": "TRK-1001"}),
            ]
        )
        self.assertIn("数据依赖冲突", output.getvalue())
        self.assertEqual(client.complete.call_count, 2)

    def test_experience_preference_falls_back_when_plan_has_no_match(self):
        """验证模型计划不含经验建议工具时回退首步并继续任务。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan(
                "Track shipment",
                "Use the supplied tracking number",
                "lookup_shipment",
                {"tracking_number": "TRK-1002"},
            ),
            _final("Shipment delivered.", ["lookup_shipment"]),
        ]
        output = StringIO()

        with redirect_stdout(output):
            result = PlanningAgent().run(
                client,
                [
                    {"role": "system", "content": "Plan the task."},
                    {"role": "user", "content": "Track TRK-1002"},
                ],
                ToolRegistry(),
                preferred_tool_sequence=["lookup_order"],
            )

        self.assertEqual(
            [execution.name for execution in result.tool_executions],
            ["lookup_shipment"],
        )
        self.assertIn("经验建议下一工具=lookup_order 未出现在当前计划", output.getvalue())
        self.assertEqual(result.response.summary, "Shipment delivered.")

    def test_stops_before_executing_plan_at_decision_limit(self):
        """验证最后一个模型决策不能留下未获验证的工具动作。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = _plan(
            "Track ORD-1001", "Find order", "lookup_order", {"order_id": "ORD-1001"}
        )
        registry = Mock(wraps=ToolRegistry())

        with self.assertRaises(PlanningLoopError):
            PlanningAgent(max_steps=1).run(
                client, [{"role": "user", "content": "Track ORD-1001"}], registry
            )

        registry.execute.assert_not_called()
        self.assertEqual(client.complete.call_count, 1)

    def test_requires_positive_integer_decision_limit(self):
        """验证布尔值、非整数和非正数不能作为决策上限。"""
        for value in (0, -1, True, 2.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    PlanningAgent(max_steps=value)


if __name__ == "__main__":
    unittest.main()