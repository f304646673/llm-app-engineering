import os
import sys
from pathlib import Path

from app.config import ConfigurationError, Settings
from app.context import ContextBuilder
from app.console import configure_logging, print_process
from app.model import ModelAPIError, ModelClient
from app.loop import AgentLoop, ToolLoopError
from app.output import OutputValidationError
from app.skills import (
    SkillCatalog,
    SkillCatalogError,
    SkillSelectionError,
    SkillSelector,
    render_skill,
)
from app.tools import ToolExecutionError, ToolProtocolError, ToolRegistry

SKILL_ROOT = Path(__file__).resolve().parent / "skills"

CUSTOMER_SUPPORT_INSTRUCTIONS = (
    "You are a customer-support assistant completing the user's task with available tools. "
    "Follow the selected Skill instructions when one is provided and never invent tool results. "
    'Return either a JSON tool request with type="tool_call", a tool name, and arguments, '
    'or a JSON final response with type="final", category, summary, and sources. '
    "The application executes at most one tool per model turn and returns its actual result "
    "before asking for the next action. Use tool results to choose later calls."
)


def main() -> int:
    """运行一次 Skill 发现、按需加载和有界工具循环任务。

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
            print_process("本次任务不使用 Skill，继续使用基础工具循环")
    except (SkillCatalogError, SkillSelectionError) as error:
        print(f"Skill selection failed: {error}", file=sys.stderr)
        return 1
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1

    registry = ToolRegistry(secret=settings.api_key)
    background = registry.descriptions()
    if skill_background:
        background = f"{background}\n\n{skill_background}"
    context_builder = ContextBuilder(
        instructions=CUSTOMER_SUPPORT_INSTRUCTIONS,
        background=background,
    )
    agent_loop = AgentLoop(max_steps=3)
    try:
        result = agent_loop.run(
            client,
            context_builder.build_messages(task),
            registry,
        )
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except (
        OutputValidationError,
        ToolExecutionError,
        ToolProtocolError,
        ToolLoopError,
    ) as error:
        print(f"Agent loop failed: {error}", file=sys.stderr)
        return 1

    print(f"Selected Skill: {selected.name if selected else 'None'}")
    print(f"Agent steps: {result.model_steps}")
    print(f"Summary: {result.response.summary}")
    print(
        "Sources: "
        + (", ".join(result.response.sources) if result.response.sources else "None")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())