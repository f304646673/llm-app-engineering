import os
import sys

from app.config import ConfigurationError, Settings
from app.context import ContextBudgetError, ContextBuilder
from app.console import configure_logging
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError
from app.planning import PlanningAgent, PlanningLoopError, PlanningProtocolError
from app.tools import ToolExecutionError, ToolProtocolError, ToolRegistry

PLANNING_INSTRUCTIONS = (
    "You are a customer-support Agent that completes the user's task using available tools. "
    "Return only a JSON plan with type=plan, a non-empty goal, and a non-empty steps array; "
    "each step must contain description, tool, and arguments. Put the next action first. "
    "The application executes only the first step, then you must revise the plan using the "
    "tool observation. When the task is complete, return a final JSON object with type=final, "
    'category, summary, and sources. Cite each tool used in sources. Never invent tool results.'
)


def main() -> int:
    """运行独立规划任务，并支持查询或更新当前进程的上下文预算。

    Returns:
        正常退出时返回 0，配置错误时返回 2。
    """
    configure_logging(os.environ.get("LLM_LOG_LEVEL", "INFO").upper())
    try:
        settings = Settings.from_env()
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2

    try:
        context_budget = int(os.environ.get("AGENT_CONTEXT_MAX_CHARS", "8192"))
        planning_agent = PlanningAgent(max_steps=6, context_budget=context_budget)
    except ValueError as error:
        print(f"Invalid agent context budget: {error}", file=sys.stderr)
        return 2

    tool_registry = ToolRegistry()
    context_builder = ContextBuilder(
        instructions=PLANNING_INSTRUCTIONS,
        background=tool_registry.descriptions(),
    )

    while True:
        try:
            command = input("Task > ").strip()
        except EOFError:
            break

        if command == "/quit":
            break
        if command == "/context-budget":
            print(f"Agent context budget: {planning_agent.context_budget} characters.")
            continue
        if command.startswith("/context-budget"):
            arguments = command.split()
            if len(arguments) != 2:
                print(
                    "Usage: /context-budget [positive_integer]",
                    file=sys.stderr,
                )
                continue
            try:
                new_budget = int(arguments[1])
                planning_agent.set_context_budget(new_budget)
            except ValueError:
                print(
                    "Invalid context budget. Usage: /context-budget [positive_integer]",
                    file=sys.stderr,
                )
                continue
            os.environ["AGENT_CONTEXT_MAX_CHARS"] = str(new_budget)
            print(f"Agent context budget set to {new_budget} characters.")
            continue
        if not command:
            continue

        try:
            result = planning_agent.run(
                ModelClient(settings),
                context_builder.build_messages(command),
                tool_registry,
            )
        except ModelAPIError as error:
            print(f"Model request failed: {error}", file=sys.stderr)
            continue
        except (
            ContextBudgetError,
            OutputValidationError,
            PlanningLoopError,
            PlanningProtocolError,
            ToolExecutionError,
            ToolProtocolError,
        ) as error:
            print(f"Agent planning failed: {error}", file=sys.stderr)
            continue

        print(f"Agent planning steps: {result.model_steps}")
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