import os
import sys
from pathlib import Path

from app.config import ConfigurationError, Settings
from app.context import ContextBudgetError, ContextBuilder
from app.console import configure_logging, print_process
from app.feedback import CorrectionLimitError, FinalResponseValidationError
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError
from app.planning import PlanningAgent, PlanningLoopError, PlanningProtocolError
from app.skills import SkillCatalog, SkillCatalogError, SkillSelectionError, SkillSelector, render_skill
from app.tools import ToolExecutionError, ToolProtocolError, ToolRegistry

SKILL_ROOT = Path(__file__).resolve().parent / "skills"

PLANNING_INSTRUCTIONS = (
    "You are a customer-support Agent that completes the user's task using available tools. "
    "Follow the selected Skill instructions when one is provided; do not invent tool results. "
    "Return a complete ordered JSON plan with type=plan, a non-empty goal, and a non-empty "
    "steps array; each step must contain description, tool, and arguments. "
    "List dependent steps after their prerequisites. For an argument taken from a prior "
    "tool result, use {\"$from_tool\":{\"tool\":\"lookup_order\","
    "\"field\":\"tracking_number\"}} as the argument value, not a text placeholder. "
    "After the full plan batch executes, use tool observations to create a revised plan if needed. "
    "When complete, return a JSON object with type=final, category, summary, and sources. "
    "Cite exactly the tools successfully used."
)


def main() -> int:
    """运行一次 Skill 发现、按需加载和工具规划任务。

    Returns:
        成功时返回 0，输入或配置错误时返回 2，模型或 Skill 流程失败时返回 1。
    """
    configure_logging(os.environ.get("LLM_LOG_LEVEL", "INFO").upper())
    try:
        settings = Settings.from_env()
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2

    try:
        task = input("Task: ").strip()
    except EOFError:
        print("Please enter a task.", file=sys.stderr)
        return 2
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

    client = ModelClient(settings)
    try:
        catalog = SkillCatalog(SKILL_ROOT)
        descriptors = catalog.discover()
        selected = SkillSelector().select(client, task, descriptors)
        skill_background = ""
        if selected is not None:
            loaded_skill = catalog.load(selected)
            skill_background = render_skill(loaded_skill)
            print_process(
                f"已按需加载 Skill={selected.name}，引用资料="
                f"{list(loaded_skill.references)}"
            )
        else:
            print_process("本次任务不使用 Skill，保留基础工具规划能力")
    except (SkillCatalogError, SkillSelectionError) as error:
        print(f"Skill selection failed: {error}", file=sys.stderr)
        return 1
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1

    registry = ToolRegistry()
    background = registry.descriptions()
    if skill_background:
        background = f"{background}\n\n{skill_background}"
    context_builder = ContextBuilder(
        instructions=PLANNING_INSTRUCTIONS,
        background=background,
    )
    try:
        result = agent.run(
            client,
            context_builder.build_messages(task),
            registry,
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
        print(f"Agent planning failed: {error}", file=sys.stderr)
        return 1

    print(f"Selected Skill: {selected.name if selected else 'None'}")
    print(f"Agent planning steps: {result.model_steps}")
    print(f"Correction attempts: {result.correction_attempts}")
    print(f"Summary: {result.response.summary}")
    print(
        "Sources: "
        + (", ".join(result.response.sources) if result.response.sources else "None")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())