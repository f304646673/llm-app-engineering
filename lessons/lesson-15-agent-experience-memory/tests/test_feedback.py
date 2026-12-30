import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from app.config import Settings
from app.model import ModelClient
from app.output import SupportResponse
from app.planning import FinalResponseValidationError, PlanningAgent
from app.planning.source_checker import validate_sources
from app.tools import ToolExecutionError, ToolRegistry
from main import main


def _plan(tool, arguments):
    """构造规划测试使用的模型计划。

    Args:
        tool: 计划请求的工具名称。
        arguments: 工具参数对象。

    Returns:
        符合计划协议的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "plan",
            "goal": "Find shipping status for ORD-1001",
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
        符合结构化输出契约的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "final",
            "category": "shipping",
            "summary": "Order ORD-1001 is in transit.",
            "sources": sources,
        }
    )


class FinalSourceGateTests(unittest.TestCase):
    """验证 final 来源门槛及其失败边界。"""

    def test_requires_exactly_the_executed_tool_sources(self):
        """验证缺少真实来源或声明未执行来源都会被拒绝。"""
        valid = SupportResponse("shipping", "In transit.", ["lookup_order"])
        missing = SupportResponse("shipping", "In transit.", [])
        unsupported = SupportResponse("shipping", "In transit.", ["fake_tool"])

        validate_sources(valid, ["lookup_order"])
        with self.assertRaisesRegex(FinalResponseValidationError, "missing tool"):
            validate_sources(missing, ["lookup_order"])
        with self.assertRaisesRegex(FinalResponseValidationError, "not executed"):
            validate_sources(unsupported, ["lookup_order"])

    def test_invalid_final_stops_without_a_correction_request(self):
        """验证 final 来源错误立即失败，不请求模型进行自动修正。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan("lookup_order", {"order_id": "ORD-1001"}),
            _final([]),
        ]

        with self.assertRaises(FinalResponseValidationError):
            PlanningAgent().run(
                client,
                [{"role": "user", "content": "Find ORD-1001"}],
                ToolRegistry(),
            )

        self.assertEqual(client.complete.call_count, 2)

    def test_tool_error_stops_without_a_retry(self):
        """验证工具执行错误终止当前运行，模型只被请求一次。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = _plan("unknown_tool", {})

        with self.assertRaisesRegex(ToolExecutionError, "unknown tool"):
            PlanningAgent().run(
                client,
                [{"role": "user", "content": "Find ORD-1001"}],
                ToolRegistry(),
            )

        self.assertEqual(client.complete.call_count, 1)

    def test_cli_does_not_save_experience_after_invalid_final(self):
        """验证 CLI 仅在来源校验通过后写入经验。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            _plan("lookup_order", {"order_id": "ORD-1001"}),
            _final([]),
        ]
        stdout = StringIO()
        stderr = StringIO()

        with tempfile.TemporaryDirectory() as temporary_directory:
            experience_path = Path(temporary_directory) / "experiences.json"
            with (
                patch(
                    "main.Settings.from_env",
                    return_value=Settings("test", "https://example.test/v1", "test-model"),
                ),
                patch("main.ModelClient", return_value=client),
                patch("main.EXPERIENCE_PATH", experience_path),
                patch("builtins.input", return_value="Find ORD-1001"),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                result = main()

            self.assertEqual(result, 1)
            self.assertIn("missing tool sources", stderr.getvalue())
            self.assertFalse(experience_path.exists())


class ExperienceFlowTests(unittest.TestCase):
    """验证已验证经验会影响后续相似任务的实际模型上下文。"""

    def test_second_similar_task_receives_saved_experience(self):
        """验证相似任务获得经验提示，不相关任务不获得经验提示。"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            experience_path = Path(temporary_directory) / "experiences.json"
            first_client = Mock(spec=ModelClient)
            first_client.complete.side_effect = [
                _plan("lookup_order", {"order_id": "ORD-1001"}),
                _plan("lookup_shipment", {"tracking_number": "TRK-1001"}),
                _final(["lookup_order", "lookup_shipment"]),
            ]
            similar_client = Mock(spec=ModelClient)
            similar_client.complete.side_effect = [
                _plan("lookup_order", {"order_id": "ORD-1002"}),
                _plan("lookup_shipment", {"tracking_number": "TRK-1002"}),
                _final(["lookup_order", "lookup_shipment"]),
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
                        return_value=Settings(
                            "test", "https://example.test/v1", "test-model"
                        ),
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
                "Find shipping status for ORD-1001. Look up the order first, then "
                "use its returned tracking number to check the shipment.",
                first_client,
            )
            similar_result, similar_output = run_task(
                "Find shipping status for ORD-1002. Look up the order first, then "
                "use its returned tracking number to check the shipment.",
                similar_client,
            )
            unrelated_result, _ = run_task(
                "Explain the refund policy for ORD-1002", unrelated_client
            )

            self.assertEqual(first_result, 0)
            self.assertEqual(similar_result, 0)
            self.assertEqual(unrelated_result, 0)
            self.assertIn(
                "优先采用最高相关经验的工具顺序=lookup_order -> lookup_shipment",
                similar_output,
            )
            self.assertIn("当前计划提出的 lookup_order 被优先选择", similar_output)

            similar_system = similar_client.complete.call_args_list[0].args[0][0][
                "content"
            ]
            self.assertIn("Verified experience hints from similar tasks", similar_system)
            experience_section = similar_system.split(
                "Verified experience hints from similar tasks", maxsplit=1
            )[1]
            self.assertNotIn("ORD-1001", experience_section)
            unrelated_system = unrelated_client.complete.call_args_list[0].args[0][0][
                "content"
            ]
            self.assertNotIn("Verified experience hints", unrelated_system)


if __name__ == "__main__":
    unittest.main()