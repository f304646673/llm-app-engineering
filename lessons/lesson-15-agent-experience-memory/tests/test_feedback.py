import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from app.config import Settings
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

        result = PlanningAgent().run(
            client,
            [{"role": "system", "content": "Plan."}, {"role": "user", "content": "Find ORD-1001"}],
            ToolRegistry(),
        )

        self.assertEqual(result.correction_attempts, 1)
        self.assertEqual(result.corrections[0].kind, "final_check")
        self.assertEqual(result.response.sources, ["lookup_order"])
        third_request = client.complete.call_args_list[2].args[0]
        self.assertIn("missing tool sources", str(third_request))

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
        with tempfile.TemporaryDirectory() as temporary_directory:
            with (
                patch(
                    "main.Settings.from_env",
                    return_value=Settings("test", "https://example.test/v1", "test-model"),
                ),
                patch("main.ModelClient", return_value=client),
                patch("main.EXPERIENCE_PATH", Path(temporary_directory) / "experiences.json"),
                patch("builtins.input", return_value="Find ORD-1001"),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                result = main()

        self.assertEqual(result, 0)
        self.assertIn(
            "计划步骤 unknown_tool 执行失败，停止本批剩余步骤并反馈",
            stdout.getvalue(),
        )
        self.assertIn("已将修正反馈加入下一次 LLM 上下文", stdout.getvalue())
        self.assertNotIn("Feedback 1 [tool_error]", stdout.getvalue())
        self.assertIn("Correction attempts: 1", stdout.getvalue())
        self.assertIn("Summary: Order ORD-1001 is in transit.", stdout.getvalue())
        self.assertNotIn("Agent planning failed", stderr.getvalue())


class ExperienceFlowTests(unittest.TestCase):
    """验证已验证经验会影响后续相似任务的实际模型上下文。"""

    def test_second_similar_task_receives_saved_experience(self):
        """验证第一次成功轨迹可在第二次相似运行中被检索并注入。"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            experience_path = Path(temporary_directory) / "experiences.json"
            first_client = Mock(spec=ModelClient)
            first_client.complete.side_effect = [
                _plan("lookup_order", {"order_id": "ORD-1001"}),
                _final(["lookup_order"]),
            ]
            second_client = Mock(spec=ModelClient)
            second_client.complete.side_effect = [
                _plan("lookup_order", {"order_id": "ORD-1002"}),
                _final(["lookup_order"]),
            ]
            unrelated_client = Mock(spec=ModelClient)
            unrelated_client.complete.side_effect = [
                _plan("lookup_order", {"order_id": "ORD-1002"}),
                _final(["lookup_order"]),
            ]

            def run_task(task, client):
                """使用指定离线客户端运行一次 CLI 任务。

                Args:
                    task: 当前任务文本。
                    client: 预置响应的离线模型客户端。

                Returns:
                    CLI 退出状态码和标准输出。
                """
                output = StringIO()
                with (
                    patch(
                        "main.Settings.from_env",
                        return_value=Settings("test", "https://example.test/v1", "test-model"),
                    ),
                    patch("main.ModelClient", return_value=client),
                    patch("main.EXPERIENCE_PATH", experience_path),
                    patch("builtins.input", return_value=task),
                    redirect_stdout(output),
                    redirect_stderr(StringIO()),
                ):
                    result = main()
                return result, output.getvalue()

            first_result, _ = run_task(
                "Find shipping status for ORD-1001", first_client
            )
            second_result, second_output = run_task(
                "Check the shipping status for ORD-1002", second_client
            )
            unrelated_result, unrelated_output = run_task(
                "Explain the refund policy for ORD-1002", unrelated_client
            )
            self.assertEqual(first_result, 0)
            self.assertEqual(second_result, 0)
            self.assertEqual(unrelated_result, 0)
            self.assertIn(
                "本次将优先采用最高相关经验的工具顺序=lookup_order", second_output
            )
            self.assertIn(
                "经验执行偏好：当前计划匹配的工具步骤将按已验证顺序优先执行",
                second_output,
            )
            self.assertNotIn("经验执行偏好", unrelated_output)

            second_system_message = second_client.complete.call_args_list[0].args[0][0][
                "content"
            ]
            experience_section = second_system_message.split(
                "Verified experience hints from similar tasks", maxsplit=1
            )[1]
            self.assertIn("Verified experience hints from similar tasks", second_system_message)
            self.assertIn("lookup_order", second_system_message)
            self.assertNotIn("ORD-1001", experience_section)
            unrelated_system_message = unrelated_client.complete.call_args_list[0].args[0][0][
                "content"
            ]
            self.assertNotIn("Verified experience hints", unrelated_system_message)


if __name__ == "__main__":
    unittest.main()