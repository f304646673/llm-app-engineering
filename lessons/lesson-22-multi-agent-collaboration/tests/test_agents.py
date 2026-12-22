import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from app.agents import AgentCoordinator, AgentHandoff, AgentMergeConflict
from app.agents.worker import LLMWorker
from app.model import ModelClient
from app.task import TaskContractBuilder
from app.tools import ToolProtocolError, ToolRegistry
from main import main


class TrackinglessRegistry(ToolRegistry):
    """模拟订单结果未提供物流单号的工具注册表。"""

    def __init__(self):
        """初始化基础订单工具和配送查询计数。"""
        super().__init__()
        self.shipment_calls = 0

    def execute(self, name, arguments):
        """在订单查询结果中移除物流单号并计数配送调用。

        Args:
            name: 注册工具名称。
            arguments: 工具参数对象。

        Returns:
            父注册表返回的结构化工具结果。
        """
        result = super().execute(name, arguments)
        if name == "lookup_order":
            result.pop("tracking_number", None)
        if name == "lookup_shipment":
            self.shipment_calls += 1
        return result


class AgentCoordinatorTests(unittest.TestCase):
    """验证契约拆分、依赖顺序、handoff 和 claim 安全合并。"""

    def setUp(self):
        """创建本测试使用的完整物流任务契约。"""
        self.contract = TaskContractBuilder().build("Find shipping status for ORD-1001")
        self.assertIsNotNone(self.contract)

    def test_delegates_in_order_and_merges_verified_sources(self):
        """验证 tracking number 经订单 handoff 传递且来源完整合并。"""
        result = AgentCoordinator().run(self.contract, ToolRegistry(), task_id="task-1")

        self.assertEqual(result.status, "completed")
        self.assertEqual(
            [handoff.worker for handoff in result.handoffs],
            ["order_specialist", "shipping_specialist"],
        )
        self.assertEqual(
            result.handoffs[1].input_data,
            {"tracking_number": "TRK-1001"},
        )
        self.assertEqual(
            result.claims["shipping.status"],
            "in_transit",
        )
        self.assertEqual(result.sources, ["lookup_order", "lookup_shipment"])

    def test_skips_shipping_worker_when_tracking_number_is_missing(self):
        """验证缺少真实物流单号时配送 worker 不执行工具。"""
        registry = TrackinglessRegistry()
        result = AgentCoordinator().run(self.contract, registry, task_id="task-2")

        self.assertEqual(result.status, "partial")
        self.assertEqual(result.handoffs[1].status, "skipped")
        self.assertEqual(registry.shipment_calls, 0)
        self.assertNotIn("shipping.status", result.claims)

    def test_llm_workers_use_role_context_and_real_handoff_input(self):
        """验证两个角色模型按依赖顺序调用并传递工具返回的物流单号。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            json.dumps(
                {
                    "type": "tool_call",
                    "name": "lookup_order",
                    "arguments": {"order_id": "ORD-1001"},
                }
            ),
            json.dumps(
                {
                    "type": "tool_call",
                    "name": "lookup_shipment",
                    "arguments": {"tracking_number": "TRK-1001"},
                }
            ),
        ]
        coordinator = AgentCoordinator(LLMWorker(client))

        result = coordinator.run(self.contract, ToolRegistry(), task_id="task-llm")

        self.assertEqual(result.status, "completed")
        self.assertEqual(client.complete.call_count, 2)
        first_messages = client.complete.call_args_list[0].args[0]
        second_messages = client.complete.call_args_list[1].args[0]
        self.assertIn("order specialist Agent", first_messages[0]["content"])
        self.assertIn("shipping specialist Agent", second_messages[0]["content"])
        self.assertIn('"tracking_number": "TRK-1001"', second_messages[1]["content"])
        self.assertEqual(result.handoffs[1].input_data, {"tracking_number": "TRK-1001"})
        self.assertEqual(result.sources, ["lookup_order", "lookup_shipment"])

    def test_invalid_llm_tool_request_is_rejected_before_execution(self):
        """验证订单 Agent 请求未授权工具或篡改参数时不执行任何工具。"""
        invalid_responses = [
            json.dumps(
                {
                    "type": "tool_call",
                    "name": "lookup_shipment",
                    "arguments": {"tracking_number": "TRK-1001"},
                }
            ),
            json.dumps(
                {
                    "type": "tool_call",
                    "name": "lookup_order",
                    "arguments": {"order_id": "ORD-1002"},
                }
            ),
        ]

        for response in invalid_responses:
            with self.subTest(response=response):
                client = Mock(spec=ModelClient)
                client.complete.return_value = response
                registry = Mock(wraps=ToolRegistry())
                coordinator = AgentCoordinator(LLMWorker(client))
                with self.assertRaises(ToolProtocolError):
                    coordinator.run(self.contract, registry, task_id="task-invalid")
                registry.execute.assert_not_called()

    def test_missing_handoff_input_skips_the_second_llm_worker(self):
        """验证订单工具未返回 tracking number 时不调用配送模型 worker。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = json.dumps(
            {
                "type": "tool_call",
                "name": "lookup_order",
                "arguments": {"order_id": "ORD-1001"},
            }
        )
        coordinator = AgentCoordinator(LLMWorker(client))

        result = coordinator.run(
            self.contract, TrackinglessRegistry(), task_id="task-no-tracking"
        )

        self.assertEqual(result.status, "partial")
        self.assertEqual(result.handoffs[1].status, "skipped")
        self.assertEqual(client.complete.call_count, 1)

    def test_rejects_conflicting_claim_values(self):
        """验证同名 claim 的矛盾值明确拒绝且不覆盖旧值。"""
        worker_handoffs = [
            AgentHandoff(
                "task-3", "order_specialist", self.contract.goal, "check order",
                {"order_id": "ORD-1001"}, "completed", {"order.status": "shipped"},
                ["lookup_order"],
            ),
            AgentHandoff(
                "task-3", "shipping_specialist", self.contract.goal, "check order",
                {"tracking_number": "TRK-1001"}, "completed",
                {"order.status": "delivered"}, ["lookup_shipment"],
            ),
        ]

        with self.assertRaisesRegex(AgentMergeConflict, "order.status"):
            AgentCoordinator().merge_handoffs(worker_handoffs, "task-3")

    def test_rejects_malformed_handoff_and_task_id_mismatch(self):
        """验证 handoff schema 错误和父任务 ID 不一致都被拒绝。"""
        with self.assertRaisesRegex(ValueError, "invalid structure"):
            AgentHandoff.from_payload({"task_id": "task-1"})

        handoff = AgentHandoff(
            "different-task", "order_specialist", self.contract.goal, "lookup",
            {"order_id": "ORD-1001"}, "completed", {"order.status": "shipped"},
            ["lookup_order"],
        )
        with self.assertRaisesRegex(AgentMergeConflict, "task ID mismatch"):
            AgentCoordinator().merge_handoffs([handoff], "expected-task")

    def test_cli_demo_displays_contract_handoffs_and_merged_sources(self):
        """验证无凭据演示展示父课契约、专责交接和来源合并。"""
        stdout = StringIO()
        with redirect_stdout(stdout):
            result = main(["--demo"])

        self.assertEqual(result, 0)
        output = stdout.getvalue()
        self.assertIn('"order_id": "ORD-1001"', output)
        self.assertIn('"worker": "order_specialist"', output)
        self.assertIn('"worker": "shipping_specialist"', output)
        self.assertIn("Coordinator status: completed", output)
        self.assertIn("Sources: lookup_order, lookup_shipment", output)

    def test_incomplete_contract_does_not_start_coordination(self):
        """验证订单任务澄清后仍无有效订单号时不启动工作流。"""
        stderr = StringIO()
        with (
            patch("builtins.input", side_effect=["Find shipping status", "not-an-id"]),
            redirect_stderr(stderr),
        ):
            result = main([])

        self.assertEqual(result, 2)
        self.assertIn("Could not build a complete task contract", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
