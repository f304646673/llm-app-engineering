import os
import sys

from app.config import ConfigurationError, Settings
from app.context import ContextBudgetError, ContextBuilder
from app.console import configure_logging
from app.feedback import CorrectionLimitError, FinalResponseValidationError
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError
from app.planning import PlanningAgent, PlanningLoopError, PlanningProtocolError
from app.tools import ToolExecutionError, ToolProtocolError, ToolRegistry

PLANNING_INSTRUCTIONS = (
    "You are a customer-support Agent that completes the user's task using available tools. "
    "Return a JSON plan with type=plan, a non-empty goal, and a non-empty steps array; "
    "each step must contain description, tool, and arguments. Put the next action first. "
    "Revise the plan using tool observations. When complete, return a JSON object with "
    "type=final, category, summary, and sources. Cite exactly the tools successfully used. "
    "Never invent tool results."
)


def main() -> int:
    """执行单次带反馈修正的规划任务并展示检查通过的答复。

    Returns:
        成功时返回 0，输入或配置错误时返回 2，模型/任务失败时返回 1。
    """
    configure_logging(os.environ.get("LLM_LOG_LEVEL", "INFO").upper())
    try:
        settings = Settings.from_env()
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2

    task = input("Task: ").strip()
    if not task:
        print("Please enter a task.", file=sys.stderr)
        return 2

    try:
        context_budget = int(os.environ.get("AGENT_CONTEXT_MAX_CHARS", "8192"))
        agent = PlanningAgent(
            max_steps=6,
            context_budget=context_budget,
            max_corrections=2,
        )
    except ValueError as error:
        print(f"Invalid agent context budget: {error}", file=sys.stderr)
        return 2

    tool_registry = ToolRegistry()
    context_builder = ContextBuilder(
        instructions=PLANNING_INSTRUCTIONS,
        background=tool_registry.descriptions(),
    )
    try:
        result = agent.run(
            ModelClient(settings),
            context_builder.build_messages(task),
            tool_registry,
        )
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except (
        ContextBudgetError,
        CorrectionLimitError,
        FinalResponseValidationError,
        OutputValidationError,
        PlanningLoopError,
        PlanningProtocolError,
        ToolExecutionError,
        ToolProtocolError,
    ) as error:
        print(f"Agent feedback failed: {error}", file=sys.stderr)
        return 1

    print(f"Agent planning steps: {result.model_steps}")
    print(f"Correction attempts: {result.correction_attempts}")
    print(
        "Context compression: "
        f"{result.context_compressions} time(s), "
        f"{result.characters_before} -> {result.characters_after} characters"
    )
    print(f"Summary: {result.response.summary}")
    print(
        "Sources: "
        + (", ".join(result.response.sources) if result.response.sources else "None")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())