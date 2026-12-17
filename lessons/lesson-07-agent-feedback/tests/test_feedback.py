import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from app.console import print_process
from app.demo import scenario_instructions
from app.feedback import (
    CorrectionLimitError,
    FinalResponseChecker,
    FinalResponseValidationError,
)
from app.model import ModelClient
from app.output import SupportResponse
from app.planning import PlanningAgent
from app.tools import ToolRegistry
from main import main


def _plan(tool, arguments):
    """构造反馈测试使用的模型计划。

    Args:
        tool: 计划请求的工具名称。
        arguments: 工具参数对象。

    Returns:
        符合 Lesson 05 计划契约的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "plan",
            "goal": "Find the shipping status for ORD-1001",
            "steps": [
                {
                    "description": "Look up the order",
                    "tool": tool,
                    "arguments": arguments,
                }
            ],
        }
    )


def _final(sources):
    """构造指定来源集合的客服 final。

    Args:
        sources: final 声明的工具来源。

    Returns:
        符合 Lesson 02 final 契约的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "final",
            "category": "shipping",
            "summary": "Order ORD-1001 is in transit.",
            "sources": sources,
        }
    )


class FinalResponseCheckerTests(unittest.TestCase):
    """验证 final 引用与实际执行工具之间的确定性约束。"""

    def test_requires_exactly_the_executed_tool_sources(self):
        """验证缺少真实来源或声明未执行来源都会被拒绝。"""
        checker = FinalResponseChecker()
        valid = SupportResponse("shipping", "In transit.", ["lookup_order"])
        missing = SupportResponse("shipping", "In transit.", [])
        unsupported = SupportResponse("shipping", "In transit.", ["fake_tool"])

        checker.check(valid, ["lookup_order"])
        with self.assertRaisesRegex(FinalResponseValidationError, "missing tool"):
            checker.check(missing, ["lookup_order"])
        with self.assertRaisesRegex(FinalResponseValidationError, "not executed"):
            checker.check(unsupported, ["lookup_order"])


class PlanningFeedbackTests(unittest.TestCase):
    """验证可恢复执行错误与最终答复检查会驱动有限修正。"""

    def test_replans_after_tool_error(self):
        """验证未知工具错误作为反馈后 Agent 改用有效工具。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan("unknown_tool", {}),
            _plan("lookup_order", {"order_id": "ORD-1001"}),
            _final(["lookup_order"]),
        ]

        result = PlanningAgent().run(
            client,
            [{"role": "system", "content": "Plan."}, {"role": "user", "content": "Find ORD-1001"}],
            ToolRegistry(),
        )

        self.assertEqual(result.correction_attempts, 1)
        self.assertEqual(result.corrections[0].kind, "tool_error")
        self.assertEqual([item.name for item in result.tool_executions], ["lookup_order"])
        second_request = client.complete.call_args_list[1].args[0]
        self.assertIn("unknown tool", str(second_request))

    def test_revises_final_after_source_check_feedback(self):
        """验证缺少工具来源的 final 被拒绝并可在反馈后修正。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan("lookup_order", {"order_id": "ORD-1001"}),
            _final([]),
            _final(["lookup_order"]),
        ]

        with patch(
            "app.planning.engine.print_process", wraps=print_process
        ) as process_logger:
            result = PlanningAgent().run(
                client,
                [
                    {"role": "system", "content": "Plan."},
                    {"role": "user", "content": "Find ORD-1001"},
                ],
                ToolRegistry(),
            )

        self.assertEqual(result.correction_attempts, 1)
        self.assertEqual(result.corrections[0].kind, "final_check")
        self.assertEqual(result.response.sources, ["lookup_order"])
        third_request = client.complete.call_args_list[2].args[0]
        self.assertIn("missing tool sources", str(third_request))
        events = [call.args[0] for call in process_logger.call_args_list]
        failure_position = next(
            index for index, event in enumerate(events) if "final 校验失败" in event
        )
        feedback_position = next(
            index
            for index, event in enumerate(events)
            if "已将修正反馈加入下一次 LLM 上下文：kind=final_check" in event
        )
        request_position = next(
            index
            for index, event in enumerate(events)
            if "第 3 次 LLM 请求开始" in event
        )
        self.assertLess(failure_position, feedback_position)
        self.assertLess(feedback_position, request_position)

    def test_stops_when_final_source_check_keeps_failing(self):
        """验证 final 来源持续不合格时耗尽修正预算并停止请求。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan("lookup_order", {"order_id": "ORD-1001"}),
            _final([]),
            _final([]),
        ]
        with (
            patch("app.planning.engine.print_process", wraps=print_process) as process_logger,
            self.assertRaisesRegex(
                CorrectionLimitError,
                r"maximum correction attempts reached \(1\)",
            ),
        ):
            PlanningAgent(max_steps=5, max_corrections=1).run(
                client,
                [{"role": "user", "content": "Find ORD-1001"}],
                ToolRegistry(),
            )

        self.assertEqual(client.complete.call_count, 3)
        events = [call.args[0] for call in process_logger.call_args_list]
        self.assertEqual(sum("final 校验失败" in event for event in events), 2)
        self.assertEqual(
            sum("已将修正反馈加入下一次 LLM 上下文" in event for event in events),
            1,
        )

    def test_stops_after_correction_budget_is_exhausted(self):
        """验证超过修正次数时不再请求模型或继续执行工具。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [_plan("unknown_tool", {}), _plan("unknown_tool", {})]

        with self.assertRaises(CorrectionLimitError):
            PlanningAgent(max_steps=4, max_corrections=1).run(
                client,
                [{"role": "user", "content": "Find ORD-1001"}],
                ToolRegistry(),
            )

        self.assertEqual(client.complete.call_count, 2)

    def test_rejects_invalid_correction_limit(self):
        """验证修正上限可为零但不能为负数、布尔值或小数。"""
        for value in (-1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    PlanningAgent(max_corrections=value)


class FeedbackFlowTests(unittest.TestCase):
    """验证 CLI 展示反馈修正后才提交成功摘要。"""

    def test_cli_runs_all_feedback_demos_through_model_client(self):
        """验证三个演示均使用模型客户端并传入对应场景指令。"""
        expected = {
            1: (0, [_plan("unknown_tool", {}), _plan("lookup_order", {"order_id": "ORD-1001"}), _final(["lookup_order"])], "unknown_tool"),
            2: (0, [_plan("lookup_order", {"order_id": "ORD-1001"}), _final([]), _final(["lookup_order"])], "first final response"),
            3: (1, [_plan("lookup_order", {"order_id": "ORD-1001"}), _final([]), _final([])], "leave sources empty"),
        }

        for scenario, (expected_status, responses, instruction_fragment) in expected.items():
            with self.subTest(scenario=scenario):
                client = Mock(spec=ModelClient)
                client.complete.side_effect = responses
                stdout = StringIO()
                stderr = StringIO()
                with (
                    patch("builtins.input", return_value=f"/demo {scenario}"),
                    patch(
                        "main.Settings.from_env",
                        return_value=Settings("test-key", "https://example.test/v1", "test-model"),
                    ),
                    patch("main.ModelClient", return_value=client) as model_client,
                    redirect_stdout(stdout),
                    redirect_stderr(stderr),
                ):
                    result = main()

                self.assertEqual(result, expected_status)
                model_client.assert_called_once()
                self.assertEqual(client.complete.call_count, len(responses))
                self.assertIn(f"[演示] LLM 场景 {scenario}", stdout.getvalue())
                system_message = client.complete.call_args_list[0].args[0][0]["content"]
                self.assertIn(instruction_fragment, system_message)
                if scenario == 3:
                    self.assertIn("Agent feedback failed:", stderr.getvalue())
                    self.assertNotIn("Summary:", stdout.getvalue())
                else:
                    self.assertIn("Summary:", stdout.getvalue())
                self.assertIn(
                    'role=user content="Find the shipping status for ORD-1001"',
                    stdout.getvalue(),
                )

    def test_demo_scenario_instructions_are_distinct(self):
        """验证三个 LLM 演示指令分别引导不同反馈路径。"""
        instructions = [scenario_instructions(scenario) for scenario in (1, 2, 3)]

        self.assertIn("unknown_tool", instructions[0])
        self.assertIn("first final response", instructions[1])
        self.assertIn("leave sources empty", instructions[2])
        with self.assertRaises(ValueError):
            scenario_instructions(4)

    def test_cli_shows_tool_error_feedback_and_corrected_result(self):
        """验证 CLI 暴露错误、修正次数和最终成功摘要。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan("unknown_tool", {}),
            _plan("lookup_order", {"order_id": "ORD-1001"}),
            _final(["lookup_order"]),
        ]
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=client),
            patch("builtins.input", return_value="Find ORD-1001"),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        self.assertIn("工具 unknown_tool 执行失败", stdout.getvalue())
        self.assertIn("已将修正反馈加入下一次 LLM 上下文", stdout.getvalue())
        self.assertNotIn("Feedback 1 [tool_error]", stdout.getvalue())
        self.assertIn("Correction attempts: 1", stdout.getvalue())
        self.assertIn("Summary: Order ORD-1001 is in transit.", stdout.getvalue())
        self.assertNotIn("Agent planning failed", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()