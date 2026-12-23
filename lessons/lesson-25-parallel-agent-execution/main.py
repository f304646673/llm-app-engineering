import json
import os
import sys

from app.agents import (
    AgentMergeConflict,
    DynamicAgentCoordinator,
    LLMTaskPlanner,
    TaskPlan,
    TaskPlanParser,
    WorkerCatalog,
)
from app.agents.worker import LLMWorker
from app.config import ConfigurationError, Settings
from app.console import configure_logging
from app.model import ModelAPIError, ModelClient
from app.task import TaskContractBuilder
from app.tools import ToolExecutionError, ToolProtocolError, ToolRegistry


class _PresetPlanner:
    """在离线 demo 中返回一份已验证的固定示例计划。"""

    def __init__(self, plan: TaskPlan):
        """保存本次演示使用的计划。

        Args:
            plan: 由真实 parser 验证过的任务图。
        """
        self.task_plan = plan

    def plan(self, contract, catalog):
        """返回预设任务图供同一协调器执行。

        Args:
            contract: 父任务契约。
            catalog: 已登记的 Worker 白名单。

        Returns:
            当前场景的动态任务图。
        """
        return self.task_plan


def _demo_plan(contract, catalog, include_shipping, include_policy=False):
    """为离线场景构造单任务、依赖任务或独立并行任务图。

    Args:
        contract: 当前场景的父任务契约。
        catalog: Worker 能力白名单。
        include_shipping: 是否增加依赖订单 handoff 的配送任务。
        include_policy: 是否增加独立的退货政策查询任务。

    Returns:
        经与真实 Manager 相同 parser 校验的任务图。
    """
    tasks = [
        {
            "id": "order_lookup",
            "worker": "order_specialist",
            "objective": "Retrieve the requested order status and registered facts.",
            "input_data": {"order_id": contract.order_id},
            "depends_on": [],
        }
    ]
    if include_shipping:
        tasks.append(
            {
                "id": "shipment_lookup",
                "worker": "shipping_specialist",
                "objective": "Retrieve shipment status using the order handoff.",
                "input_data": {
                    "tracking_number": {
                        "$from_task": {
                            "task_id": "order_lookup",
                            "claim": "order.tracking_number",
                        }
                    }
                },
                "depends_on": ["order_lookup"],
            }
        )
    if include_policy:
        tasks.append(
            {
                "id": "policy_lookup",
                "worker": "policy_specialist",
                "objective": "Retrieve the registered return policy independently.",
                "input_data": {"policy_code": "RETURNS-30D"},
                "depends_on": [],
            }
        )
    response = json.dumps(
        {"type": "task_plan", "goal": contract.goal, "tasks": tasks}
    )
    return TaskPlanParser.parse(response, contract, catalog)


def _print_result(result):
    """展示动态计划、Worker handoff 和聚合结果。

    Args:
        result: 已完成协调的结果对象。
    """
    print(f"Coordinator status: {result.status}")
    print(f"Merged claims: {json.dumps(result.claims, ensure_ascii=False, sort_keys=True)}")
    print(f"Sources: {', '.join(result.sources) if result.sources else 'None'}")


def _run_demo(builder):
    """用两个不同目标演示主 Agent 动态选择子任务图。

    Args:
        builder: 生成父任务契约的构造器。

    Returns:
        两个离线场景均完成时返回 0，否则返回 1。
    """
    catalog = WorkerCatalog()
    scenarios = (
        ("Order status: one Worker", "Find order status for ORD-1001", False, False),
        ("Shipping status: dependent Workers", "Find shipping status for ORD-1001", True, False),
        (
            "Independent Workers: parallel fan-out",
            "Find order status and return policy for ORD-1001",
            False,
            True,
        ),
    )
    for title, request, include_shipping, include_policy in scenarios:
        print(f"\n=== {title} ===")
        contract = builder.build(request)
        if contract is None:
            print("Could not build a complete task contract.", file=sys.stderr)
            return 2
        print(contract.to_prompt())
        plan = _demo_plan(contract, catalog, include_shipping, include_policy)
        coordinator = DynamicAgentCoordinator(_PresetPlanner(plan), catalog=catalog)
        result = coordinator.run(contract, ToolRegistry())
        _print_result(result)
        if result.status != "completed":
            return 1
    return 0


def main(argv=None) -> int:
    """读取用户任务并运行动态 Manager/Worker 协作流程。

    Args:
        argv: 可选应用参数；`--demo` 展示两个离线任务图。

    Returns:
        两个 demo 或实际任务成功时返回 0；配置、模型或协作失败时返回非零值。
    """
    arguments = list(argv or [])
    if arguments not in ([], ["--demo"]):
        print("Usage: ./run.sh [--demo]", file=sys.stderr)
        return 2
    configure_logging(os.environ.get("LLM_LOG_LEVEL", "INFO").upper())
    builder = TaskContractBuilder()
    if arguments == ["--demo"]:
        try:
            return _run_demo(builder)
        except (AgentMergeConflict, ToolExecutionError, ToolProtocolError, ValueError) as error:
            print(f"Agent coordination failed: {error}", file=sys.stderr)
            return 1

    request = input("Task: ").strip()
    if not request:
        print("Please enter a task.", file=sys.stderr)
        return 2
    try:
        contract = builder.build(request)
        if contract is None:
            print("A valid order ID is required for an order or shipping task.")
            clarification = input("Order ID (for example ORD-1001): ").strip()
            contract = builder.build(f"{request}\nClarification: {clarification}")
        if contract is None:
            print("Could not build a complete task contract.", file=sys.stderr)
            return 2
        print(contract.to_prompt())
        settings = Settings.from_env()
        client = ModelClient(settings)
        catalog = WorkerCatalog()
        coordinator = DynamicAgentCoordinator(
            LLMTaskPlanner(client), LLMWorker(client), catalog
        )
        result = coordinator.run(contract, ToolRegistry())
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except (AgentMergeConflict, ToolExecutionError, ToolProtocolError, ValueError) as error:
        print(f"Agent coordination failed: {error}", file=sys.stderr)
        return 1

    _print_result(result)
    return 0 if result.status == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))