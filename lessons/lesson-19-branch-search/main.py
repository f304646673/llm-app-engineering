from app.planning import BranchSearchAgent, RouteEnvironment


def main() -> int:
    """执行一次有预算的本地路线搜索并展示回退和验收结果。

    Returns:
        找到目标时返回 0，预算内无解时返回 1。
    """
    goal = "Deliver a parcel from depot to customer without external side effects."
    print(f"Task contract: {goal}; max actions=3")
    result = BranchSearchAgent().search(
        RouteEnvironment(), start="depot", goal_state="customer", budget=3
    )
    if not result.success:
        print(
            f"Search failed: budget exhausted; attempted={len(result.events)} branch event(s)"
        )
        return 1

    route_names = [str(step.arguments["route"]) for step in result.path]
    print(f"Accepted route: {' -> '.join(route_names)}")
    print(f"Final state: {result.final_state}")
    print(f"Remaining search budget: {result.remaining_budget}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())