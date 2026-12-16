import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock
from unittest.mock import patch

from app.config import Settings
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
from main import main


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


def _final(summary, sources):
    """构造规划测试使用的最终答复。

    Args:
        summary: 最终答复摘要。
        sources: 答复引用的工具名称。

    Returns:
        符合 Lesson 02 final 契约的 JSON 文本。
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
    """验证流程提示在终端使用专属颜色并同步刷新。"""

    def test_process_output_uses_color_and_flushes(self):
        """验证 TTY 流程提示包含颜色前缀且调用 flush。"""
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
        final = parse_planning_action(_final("The order shipped.", ["lookup_order"]))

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

    def test_replans_after_order_observation(self):
        """验证订单结果影响后续计划并完成物流查询。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan(
                "Track ORD-1001",
                "Find the order tracking number",
                "lookup_order",
                {"order_id": "ORD-1001"},
            ),
            _plan(
                "Track ORD-1001",
                "Track the shipment found in the order",
                "lookup_shipment",
                {"tracking_number": "TRK-1001"},
            ),
            _final("Order ORD-1001 is in transit.", ["lookup_order", "lookup_shipment"]),
        ]

        result = PlanningAgent().run(
            client,
            [{"role": "system", "content": "Plan the task."}, {"role": "user", "content": "Track ORD-1001"}],
            ToolRegistry(),
        )

        self.assertEqual(result.model_steps, 3)
        self.assertEqual(len(result.plans), 2)
        self.assertEqual(
            [execution.name for execution in result.tool_executions],
            ["lookup_order", "lookup_shipment"],
        )
        second_request = client.complete.call_args_list[1].args[0]
        self.assertIn('"tracking_number": "TRK-1001"', str(second_request))
        self.assertEqual(result.response.summary, "Order ORD-1001 is in transit.")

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


class PlanningFlowTests(unittest.TestCase):
    """验证 CLI 规划流程、计划展示和 Session 历史集成。"""

    def test_cli_updates_and_queries_context_budget_during_session(self):
        """验证预算可在运行中查询和调整，非法值不改变当前预算。"""
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch.dict("os.environ", {"AGENT_CONTEXT_MAX_CHARS": "8192"}),
            patch(
                "main.Settings.from_env",
                return_value=Settings("test", "https://example.test/v1", "test-model"),
            ),
            patch(
                "builtins.input",
                side_effect=[
                    "/context-budget",
                    "/context-budget 2048",
                    "/context-budget 0",
                    "/context-budget invalid",
                    "/context-budget 4096 extra",
                    "/context-budget",
                    "/quit",
                ],
            ),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()
            self.assertEqual(os.environ["AGENT_CONTEXT_MAX_CHARS"], "2048")

        self.assertEqual(result, 0)
        output = stdout.getvalue()
        self.assertIn("Agent context budget: 8192 characters.", output)
        self.assertIn("Agent context budget set to 2048 characters.", output)
        self.assertIn("Agent context budget: 2048 characters.", output)
        self.assertEqual(stderr.getvalue().count("Invalid context budget. Usage:"), 2)
        self.assertIn("Usage: /context-budget [positive_integer]", stderr.getvalue())

    def test_cli_shows_revised_plan_and_final_summary(self):
        """验证计划经观察修订并在当前任务中完成。"""
        client = Mock(spec=ModelClient)
        model_responses = [
            _plan(
                "Track ORD-1001",
                "Find the order tracking number",
                "lookup_order",
                {"order_id": "ORD-1001"},
            ),
            _plan(
                "Track ORD-1001",
                "Track the shipment found in the order",
                "lookup_shipment",
                {"tracking_number": "TRK-1001"},
            ),
            _final("Order ORD-1001 is in transit.", ["lookup_order", "lookup_shipment"]),
        ]
        stdout = StringIO()
        stderr = StringIO()

        def complete(messages):
            """检查每次模型调用前实际上下文已按序输出。"""
            visible_output = stdout.getvalue()
            context_start = visible_output.rindex("LLM 上下文组装完成")
            request_start = visible_output.rindex("LLM 请求开始")
            self.assertLess(context_start, request_start)
            request_context = visible_output[context_start:request_start]
            for index, message in enumerate(messages, start=1):
                content = json.dumps(message.get("content", ""), ensure_ascii=False)
                self.assertIn(
                    f"上下文消息[{index}/{len(messages)}] "
                    f"role={message.get('role', 'unknown')} content={content}",
                    request_context,
                )
            return model_responses.pop(0)

        client.complete.side_effect = complete
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=client),
            patch(
                "builtins.input",
                side_effect=["Track ORD-1001", "/quit"],
            ),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        output = stdout.getvalue()
        context_start = output.index("第 1 次 LLM 上下文组装完成")
        request_start = output.index("第 1 次 LLM 请求开始", context_start)
        request_context = output[context_start:request_start]
        self.assertIn('上下文消息[1/2] role=system content=', request_context)
        self.assertIn(
            '上下文消息[2/2] role=user content="Track ORD-1001"',
            request_context,
        )
        self.assertIn("上下文预算检查：", output)
        self.assertIn("未超限，保留完整消息轨迹", output)
        self.assertNotIn("\033[", request_context)
        milestones = [
            "LLM 响应解析为计划：goal=Track ORD-1001；下一工具=lookup_order",
            "调用工具 lookup_order",
            "工具 lookup_order 返回",
            "已将模型计划和工具观察加入下一次 LLM 上下文",
            "第 2 次 LLM 上下文已准备",
            "第 2 次 LLM 请求开始",
        ]
        positions = [output.index(milestone) for milestone in milestones]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("Plan revision ", output)
        self.assertNotIn("Tool called: ", output)
        self.assertIn("Summary: Order ORD-1001 is in transit.", output)
        self.assertNotIn("Agent planning failed", stderr.getvalue())
        self.assertEqual(client.complete.call_count, 3)


if __name__ == "__main__":
    unittest.main()