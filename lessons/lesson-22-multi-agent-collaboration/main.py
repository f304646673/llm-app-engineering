import json
import sys

from app.agents import AgentCoordinator, AgentMergeConflict
from app.task import TaskContractBuilder
from app.tools import ToolExecutionError, ToolRegistry


DEMO_REQUEST = "Find shipping status for ORD-1001"


def main(argv=None) -> int:
    """构造任务契约并运行本地专责 Agent 协调流程。

    Args:
        argv: 可选应用参数；`--demo` 运行固定离线场景。

    Returns:
        协作成功时返回 0，输入、交接或合并失败时返回非零值。
    """
    arguments = list(argv or [])
    if arguments not in ([], ["--demo"]):
        print("Usage: ./run.sh [--demo]", file=sys.stderr)
        return 2

    request = DEMO_REQUEST if arguments == ["--demo"] else input("Task: ").strip()
    if not request:
        print("Please enter a task.", file=sys.stderr)
        return 2

    builder = TaskContractBuilder()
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

        result = AgentCoordinator().run(contract, ToolRegistry())
    except (AgentMergeConflict, ToolExecutionError, ValueError) as error:
        print(f"Agent coordination failed: {error}", file=sys.stderr)
        return 1

    for handoff in result.handoffs:
        print(json.dumps(handoff.to_payload(), ensure_ascii=False, indent=2))
    print(f"Coordinator status: {result.status}")
    print(f"Merged claims: {json.dumps(result.claims, ensure_ascii=False, sort_keys=True)}")
    print(f"Sources: {', '.join(result.sources) if result.sources else 'None'}")
    return 0 if result.status == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
