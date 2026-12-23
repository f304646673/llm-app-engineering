_SCENARIO_INSTRUCTIONS = {
    1: (
        "For this demonstration, first plan a call to the unavailable tool "
        "`unknown_tool` with empty arguments. After the tool_error feedback, "
        "revise the plan to use lookup_order with order_id ORD-1001, then "
        "complete the task with sources matching successfully executed tools."
    ),
    2: (
        "For this demonstration, use lookup_order for ORD-1001. In your first "
        "final response, intentionally omit lookup_order from sources. After "
        "the final_check feedback, correct the final response and cite all "
        "successfully executed tools."
    ),
    3: (
        "For this demonstration, use lookup_order for ORD-1001. Whenever you "
        "produce a final response, intentionally leave sources empty, including "
        "after final_check feedback, so the bounded correction limit is visible."
    ),
}


def scenario_instructions(scenario: int) -> str:
    """返回指定 LLM 演示场景的追加指令。

    Args:
        scenario: 演示编号，支持 1、2、3。

    Returns:
        引导模型尝试触发对应反馈路径的指令。

    Raises:
        ValueError: 场景编号不受支持时抛出。
    """
    try:
        return _SCENARIO_INSTRUCTIONS[scenario]
    except KeyError as error:
        raise ValueError("demo scenario must be 1, 2, or 3") from error


def correction_limit(scenario: int) -> int:
    """返回指定演示场景使用的修正次数上限。

    Args:
        scenario: 演示编号。

    Returns:
        场景 3 使用 1 次修正，其余场景使用默认的 2 次。
    """
    return 1 if scenario == 3 else 2