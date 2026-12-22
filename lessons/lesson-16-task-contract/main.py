import os
import sys

from app.config import ConfigurationError, Settings
from app.context import ContextBuilder
from app.console import configure_logging
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError
from app.planning import PlanningAgent, PlanningLoopError, PlanningProtocolError
from app.task import (
    IntakeInputError,
    IntakeLimitError,
    IntakeProtocolError,
    TaskIntake,
    UnsupportedTaskError,
)
from app.tools import ToolExecutionError, ToolProtocolError, ToolRegistry

PLANNING_INSTRUCTIONS = (
    "You are a customer-support Agent that completes the user's task using available tools. "
    "Return only a JSON plan with type=plan, a non-empty goal, and a non-empty steps array; "
    "each step must contain description, tool, and arguments. Use only tools listed "
    "in the task contract. Put the next action first. "
    "Revise the plan using each tool observation. When the task is complete, return a final "
    "JSON object with type=final, category, summary, and sources. Cite the tools used. "
    "Never invent tool results."
)


def main() -> int:
    """执行单次有界规划任务并展示结构化最终答复。

    Returns:
        成功时返回 0，输入或配置错误时返回 2，模型或规划失败时返回 1。
    """
    configure_logging(os.environ.get("LLM_LOG_LEVEL", "INFO").upper())
    try:
        settings = Settings.from_env()
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2

    request = input("Task: ").strip()
    if not request:
        print("Please enter a task.", file=sys.stderr)
        return 2

    tool_registry = ToolRegistry()
    model_client = ModelClient(settings)
    try:
        contract = TaskIntake().collect(model_client, request, tool_registry)
    except ModelAPIError as error:
        print(f"Task intake model request failed: {error}", file=sys.stderr)
        return 1
    except (
        IntakeInputError,
        IntakeLimitError,
        IntakeProtocolError,
        UnsupportedTaskError,
        ValueError,
    ) as error:
        print(f"Task intake failed: {error}", file=sys.stderr)
        return 2

    planning_registry = ToolRegistry(allowed_tools=contract.tools)
    context_builder = ContextBuilder(
        instructions=PLANNING_INSTRUCTIONS,
        background=planning_registry.descriptions(),
    )
    planning_agent = PlanningAgent(max_steps=6)
    try:
        result = planning_agent.run(
            model_client,
            context_builder.build_messages(contract.to_prompt()),
            planning_registry,
        )
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except (
        OutputValidationError,
        PlanningLoopError,
        PlanningProtocolError,
        ToolExecutionError,
        ToolProtocolError,
    ) as error:
        print(f"Agent planning failed: {error}", file=sys.stderr)
        return 1

    print(f"Agent planning steps: {result.model_steps}")
    print(f"Task goal: {contract.goal}")
    print(f"Summary: {result.response.summary}")
    print(
        "Sources: "
        + (", ".join(result.response.sources) if result.response.sources else "None")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())