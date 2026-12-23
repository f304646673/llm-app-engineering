import json
import threading
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import Mock

from app.agents import (
    AgentHandoff,
    AgentMergeConflict,
    DynamicAgentCoordinator,
    LLMTaskPlanner,
    PlannedTask,
    TaskPlan,
    TaskPlanError,
    TaskPlanParser,
    WorkerCatalog,
)
from app.agents.worker import LLMWorker
from app.model import ModelClient
from app.task import TaskContractBuilder
from app.tools import ToolCallRequest, ToolProtocolError, ToolRegistry


class StaticPlanner:
    """在测试中返回预先构造的 Manager 计划。"""

    def __init__(self, plan):
        """保存本次测试要验证的计划。

        Args:
            plan: 预期由协调器进行二次验证的计划对象。
        """
        self.task_plan = plan

    def plan(self, contract, catalog):
        """返回预设计划。

        Args:
            contract: 父任务契约。
            catalog: Worker 白名单。

        Returns:
            测试预设的任务计划。
        """
        return self.task_plan


class CountingRegistry(ToolRegistry):
    """记录工具调用并可模拟某个本地查询失败。"""

    def __init__(self, missing_order=False, missing_tracking=False):
        """初始化工具计数及失败场景。

        Args:
            missing_order: 为真时模拟订单不存在。
            missing_tracking: 为真时从已找到的订单结果中移除物流号。
        """
        super().__init__()
        self.calls = []
        self.missing_order = missing_order
        self.missing_tracking = missing_tracking

    def execute(self, name, arguments):
        """记录调用后执行父注册表工具或返回模拟结果。

        Args:
            name: 注册工具名称。
            arguments: 工具参数对象。

        Returns:
            注册工具的结构化结果。
        """
        self.calls.append((name, dict(arguments)))
        if name == "lookup_order" and self.missing_order:
            return {"order_id": arguments["order_id"], "found": False}
        result = super().execute(name, arguments)
        if name == "lookup_order" and self.missing_tracking:
            result.pop("tracking_number", None)
        return result


class FailFirstOrderRegistry(CountingRegistry):
    """只让首次订单查询失败，以验证其他独立任务仍能执行。"""

    def __init__(self):
        """初始化调用记录和订单失败计数。"""
        super().__init__()
        self.order_attempts = 0

    def execute(self, name, arguments):
        """首次订单调用返回未找到，之后调用父注册表。

        Args:
            name: 注册工具名称。
            arguments: 工具参数对象。

        Returns:
            模拟失败或父注册表的工具结果。
        """
        if name == "lookup_order" and self.order_attempts == 0:
            self.order_attempts += 1
            self.calls.append((name, dict(arguments)))
            return {"order_id": arguments["order_id"], "found": False}
        if name == "lookup_order":
            self.order_attempts += 1
        return super().execute(name, arguments)


class BarrierRegistry(CountingRegistry):
    """用屏障证明两个独立工具调用确实同时进入执行区。"""

    def __init__(self):
        """初始化等待两个独立查询会合的屏障。"""
        super().__init__()
        self.barrier = threading.Barrier(2)

    def execute(self, name, arguments):
        """在独立查询均已启动后执行本地工具。"""
        if name in {"lookup_order", "lookup_return_policy"}:
            self.barrier.wait(timeout=2)
        return super().execute(name, arguments)


class FixedWorkerCaller:
    """为协调器测试返回一个固定工具提案。"""

    def __init__(self, request):
        """保存 Worker 应返回的工具调用。

        Args:
            request: 固定的工具调用请求。
        """
        self.request = request

    def request_tool(self, worker, objective, contract, input_data, allowed_tool):
        """返回固定提案而不执行工具。

        Args:
            worker: 当前 Worker 名称。
            objective: 分配给 Worker 的目标。
            contract: 父任务契约。
            input_data: 已解析的 Worker 输入。
            allowed_tool: 当前唯一授权工具。

        Returns:
            固定工具提案。
        """
        return self.request


class DynamicOrchestrationTests(unittest.TestCase):
    """验证动态任务图、Worker 派发和 handoff 安全边界。"""

    def setUp(self):
        """创建订单契约和默认 Worker 目录。"""
        self.catalog = WorkerCatalog()
        self.contract = TaskContractBuilder().build("Find order status for ORD-1001")
        self.shipping_contract = TaskContractBuilder().build(
            "Find shipping status for ORD-1001"
        )
        self.assertIsNotNone(self.contract)
        self.assertIsNotNone(self.shipping_contract)

    def _plan(self, contract, tasks):
        """通过真实 parser 构造测试使用的有效任务图。

        Args:
            contract: 对应的父任务契约。
            tasks: 子任务字典序列。

        Returns:
            经过完整验证的任务计划。
        """
        payload = {"type": "task_plan", "goal": contract.goal, "tasks": tasks}
        return TaskPlanParser.parse(json.dumps(payload), contract, self.catalog)

    def _order_task(self):
        """返回查询当前契约订单的最小合法子任务。"""
        return {
            "id": "order_lookup",
            "worker": "order_specialist",
            "objective": "Retrieve the requested order status.",
            "input_data": {"order_id": "ORD-1001"},
            "depends_on": [],
        }

    def _shipping_tasks(self):
        """返回订单查询及使用真实 tracking claim 的配送任务。"""
        order_task = self._order_task()
        order_task["objective"] = "Retrieve the order and its tracking number."
        return [
            order_task,
            {
                "id": "shipment_lookup",
                "worker": "shipping_specialist",
                "objective": "Retrieve the shipment status.",
                "input_data": {
                    "tracking_number": {
                        "$from_task": {
                            "task_id": "order_lookup",
                            "claim": "order.tracking_number",
                        }
                    }
                },
                "depends_on": ["order_lookup"],
            },
        ]

    def test_order_goal_runs_only_the_dynamically_selected_worker(self):
        """验证只查订单的目标生成并执行单个订单 Worker。"""
        plan = self._plan(self.contract, [self._order_task()])
        registry = CountingRegistry()
        result = DynamicAgentCoordinator(StaticPlanner(plan)).run(
            self.contract, registry
        )

        self.assertEqual(len(result.plan.tasks), 1)
        self.assertEqual([handoff.worker for handoff in result.handoffs], ["order_specialist"])
        self.assertEqual([call[0] for call in registry.calls], ["lookup_order"])
        self.assertEqual(result.status, "completed")

    def test_shipping_plan_uses_real_predecessor_claim(self):
        """验证动态双任务计划把订单工具返回的 tracking number 交给配送 Worker。"""
        plan = self._plan(self.shipping_contract, self._shipping_tasks())
        registry = CountingRegistry()
        result = DynamicAgentCoordinator(StaticPlanner(plan)).run(
            self.shipping_contract, registry
        )

        self.assertEqual(len(result.plan.tasks), 2)
        self.assertEqual(
            result.handoffs[1].input_data,
            {"tracking_number": "TRK-1001"},
        )
        self.assertEqual(registry.calls[1], ("lookup_shipment", {"tracking_number": "TRK-1001"}))
        self.assertEqual(result.claims["shipping.status"], "in_transit")
        self.assertEqual(result.sources, ["lookup_order", "lookup_shipment"])

    def test_independent_workers_overlap_and_results_follow_plan_order(self):
        """验证独立 Worker 重叠执行，依赖批次与最终汇总仍按计划顺序。"""
        tasks = self._shipping_tasks()
        tasks.append(
            {
                "id": "policy_lookup",
                "worker": "policy_specialist",
                "objective": "Retrieve the return policy independently.",
                "input_data": {"policy_code": "RETURNS-30D"},
                "depends_on": [],
            }
        )
        plan = self._plan(self.shipping_contract, tasks)
        registry = BarrierRegistry()
        with redirect_stdout(StringIO()):
            result = DynamicAgentCoordinator(StaticPlanner(plan)).run(
                self.shipping_contract, registry
            )

        self.assertEqual(
            [handoff.subtask_id for handoff in result.handoffs],
            ["order_lookup", "shipment_lookup", "policy_lookup"],
        )
        self.assertEqual(
            result.sources,
            ["lookup_order", "lookup_shipment", "lookup_return_policy"],
        )
        self.assertEqual(result.claims["policy.return_window_days"], 30)
        self.assertEqual(result.status, "completed")

    def test_invalid_worker_is_rejected_before_any_tool_call(self):
        """验证协调器会复核 Planner 返回值并在工具执行前拒绝未知 Worker。"""
        invalid_task = PlannedTask(
            "untrusted", "unregistered_worker", "do work", {"order_id": "ORD-1001"}, ()
        )
        registry = Mock(wraps=ToolRegistry())
        coordinator = DynamicAgentCoordinator(
            StaticPlanner(TaskPlan(self.contract.goal, (invalid_task,)))
        )

        with self.assertRaisesRegex(TaskPlanError, "unknown worker"):
            coordinator.run(self.contract, registry)

        registry.execute.assert_not_called()

    def test_shipping_literal_is_rejected_before_any_tool_call(self):
        """验证 Manager 不能自行编造物流号并绕过前序订单 handoff。"""
        payload = {
            "type": "task_plan",
            "goal": self.shipping_contract.goal,
            "tasks": [
                {
                    "id": "shipment_lookup",
                    "worker": "shipping_specialist",
                    "objective": "Look up a shipment.",
                    "input_data": {"tracking_number": "TRK-1001"},
                    "depends_on": [],
                }
            ],
        }
        invalid_task = PlannedTask(
            "shipment_lookup",
            "shipping_specialist",
            "Look up a shipment.",
            payload["tasks"][0]["input_data"],
            (),
        )
        registry = Mock(wraps=ToolRegistry())
        coordinator = DynamicAgentCoordinator(
            StaticPlanner(TaskPlan(self.shipping_contract.goal, (invalid_task,)))
        )

        with self.assertRaisesRegex(TaskPlanError, "reference"):
            coordinator.run(self.shipping_contract, registry)

        registry.execute.assert_not_called()

    def test_failed_dependency_skips_dependent_worker(self):
        """验证订单失败后依赖它的配送 Worker 被跳过。"""
        plan = self._plan(self.shipping_contract, self._shipping_tasks())
        registry = CountingRegistry(missing_order=True)
        result = DynamicAgentCoordinator(StaticPlanner(plan)).run(
            self.shipping_contract, registry
        )

        self.assertEqual(result.status, "partial")
        self.assertEqual([item.status for item in result.handoffs], ["failed", "skipped"])
        self.assertEqual([call[0] for call in registry.calls], ["lookup_order"])

    def test_independent_task_runs_after_failed_dependency(self):
        """验证订单失败会跳过配送依赖，但不阻塞后续独立订单任务。"""
        tasks = self._shipping_tasks()
        tasks.append(
            {
                "id": "independent_order",
                "worker": "order_specialist",
                "objective": "Independently retrieve the order status.",
                "input_data": {"order_id": "ORD-1001"},
                "depends_on": [],
            }
        )
        plan = self._plan(self.shipping_contract, tasks)
        registry = FailFirstOrderRegistry()
        result = DynamicAgentCoordinator(StaticPlanner(plan)).run(
            self.shipping_contract, registry
        )

        self.assertEqual(
            [handoff.status for handoff in result.handoffs],
            ["failed", "skipped", "completed"],
        )
        self.assertEqual(
            [call[0] for call in registry.calls], ["lookup_order", "lookup_order"]
        )

    def test_missing_claim_skips_dependent_worker(self):
        """验证完成的订单 handoff 缺少物流号时不运行配送工具。"""
        plan = self._plan(self.shipping_contract, self._shipping_tasks())
        registry = CountingRegistry(missing_tracking=True)
        result = DynamicAgentCoordinator(StaticPlanner(plan)).run(
            self.shipping_contract, registry
        )

        self.assertEqual(result.handoffs[0].status, "completed")
        self.assertEqual(result.handoffs[1].status, "skipped")
        self.assertEqual([call[0] for call in registry.calls], ["lookup_order"])

    def test_worker_cannot_change_authorized_tool_or_input(self):
        """验证协调器拒绝偏离授权的 Worker 提案且不执行任何工具。"""
        plan = self._plan(self.contract, [self._order_task()])
        registry = Mock(wraps=ToolRegistry())
        caller = FixedWorkerCaller(
            ToolCallRequest("lookup_shipment", {"tracking_number": "TRK-1001"})
        )
        coordinator = DynamicAgentCoordinator(StaticPlanner(plan), caller)

        with self.assertRaises(ToolProtocolError):
            coordinator.run(self.contract, registry)

        registry.execute.assert_not_called()

    def test_parser_rejects_reference_not_listed_as_dependency(self):
        """验证 handoff 引用必须来自显式声明且较早出现的依赖任务。"""
        tasks = self._shipping_tasks()
        tasks[1]["depends_on"] = []
        payload = {
            "type": "task_plan",
            "goal": self.shipping_contract.goal,
            "tasks": tasks,
        }

        with self.assertRaisesRegex(TaskPlanError, "dependency"):
            TaskPlanParser.parse(
                json.dumps(payload), self.shipping_contract, self.catalog
            )

    def test_parser_rejects_malformed_and_oversized_task_graphs(self):
        """验证非法 JSON、重复 ID、未知依赖、超限任务和额外字段都被拒绝。"""
        valid_task = self._order_task()
        duplicate_tasks = [dict(valid_task), dict(valid_task)]
        unknown_dependency = dict(valid_task, depends_on=["missing_task"])
        oversized_tasks = [
            dict(valid_task, id=f"order_{index}") for index in range(5)
        ]
        extra_field = dict(valid_task, extra="not allowed")
        responses = [
            "{not-json",
            json.dumps({"type": "task_plan", "goal": self.contract.goal, "tasks": duplicate_tasks}),
            json.dumps({"type": "task_plan", "goal": self.contract.goal, "tasks": [unknown_dependency]}),
            json.dumps({"type": "task_plan", "goal": self.contract.goal, "tasks": oversized_tasks}),
            json.dumps({"type": "task_plan", "goal": self.contract.goal, "tasks": [extra_field]}),
        ]

        for response in responses:
            with self.subTest(response=response), self.assertRaises(TaskPlanError):
                TaskPlanParser.parse(response, self.contract, self.catalog)

    def test_manager_prompt_includes_allowlisted_worker_catalog(self):
        """验证 Manager 的 LLM 请求包含 Worker 能力与严格任务计划协议。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = json.dumps(
            {
                "type": "task_plan",
                "goal": self.contract.goal,
                "tasks": [self._order_task()],
            }
        )
        plan = LLMTaskPlanner(client).plan(self.contract, self.catalog)

        self.assertEqual(len(plan.tasks), 1)
        messages = client.complete.call_args.args[0]
        self.assertIn("order_specialist", messages[0]["content"])
        self.assertIn("task_plan", messages[0]["content"])

    def test_manager_worker_and_tool_events_follow_execution_order(self):
        """验证 Manager 计划、Worker 提案和工具执行日志依次出现。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            json.dumps(
                {
                    "type": "task_plan",
                    "goal": self.contract.goal,
                    "tasks": [self._order_task()],
                }
            ),
            json.dumps(
                {
                    "type": "tool_call",
                    "name": "lookup_order",
                    "arguments": {"order_id": "ORD-1001"},
                }
            ),
        ]
        coordinator = DynamicAgentCoordinator(
            LLMTaskPlanner(client), LLMWorker(client), self.catalog
        )
        output = StringIO()

        with redirect_stdout(output):
            result = coordinator.run(self.contract, ToolRegistry())

        self.assertEqual(result.status, "completed")
        self.assertEqual(client.complete.call_count, 2)
        messages = output.getvalue()
        event_positions = [
            messages.index("LLM manager 生成动态 task plan"),
            messages.index("动态 task plan 已通过校验"),
            messages.index("LLM Agent worker=order_specialist 请求工具提案"),
            messages.index("执行工具 name=lookup_order"),
            messages.index("worker=order_specialist tool=lookup_order result="),
        ]
        self.assertEqual(event_positions, sorted(event_positions))

    def test_merge_rejects_conflicting_claims(self):
        """验证动态 handoff 汇总拒绝对同名事实的矛盾值。"""
        first = AgentHandoff(
            "root", "first", "order_specialist", self.contract.goal, "first",
            {"order_id": "ORD-1001"}, "completed", {"order.status": "shipped"},
            ["lookup_order"],
        )
        second = AgentHandoff(
            "root", "second", "shipping_specialist", self.contract.goal, "second",
            {"tracking_number": "TRK-1001"}, "completed", {"order.status": "delivered"},
            ["lookup_shipment"],
        )
        plan = self._plan(self.contract, [self._order_task()])
        coordinator = DynamicAgentCoordinator(StaticPlanner(plan))

        with self.assertRaisesRegex(AgentMergeConflict, "order.status"):
            coordinator.merge_handoffs([first, second], "root")

    def test_merge_rejects_handoff_worker_not_in_validated_plan(self):
        """验证聚合器拒绝与计划子任务及 Worker 映射不符的 handoff。"""
        plan = self._plan(self.contract, [self._order_task()])
        handoff = AgentHandoff(
            "root", "order_lookup", "shipping_specialist", self.contract.goal,
            "lookup order", {"order_id": "ORD-1001"}, "completed",
            {"order.status": "shipped"}, ["lookup_order"],
        )
        coordinator = DynamicAgentCoordinator(StaticPlanner(plan))

        with self.assertRaisesRegex(AgentMergeConflict, "does not match the plan"):
            coordinator.merge_handoffs([handoff], "root", plan)


if __name__ == "__main__":
    unittest.main()