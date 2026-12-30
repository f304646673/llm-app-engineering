import os
import sys
import tempfile
from pathlib import Path

from app.config import ConfigurationError, Settings
from app.context import ContextBuilder
from app.console import configure_logging, print_process
from app.memory import ExperienceGovernance, ExperienceStorageError, render_experiences
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError
from app.planning import (
    FinalResponseValidationError,
    PlanningAgent,
    PlanningLoopError,
    PlanningProtocolError,
)
from app.tools import ToolExecutionError, ToolProtocolError, ToolRegistry

EXPERIENCE_PATH = Path(__file__).resolve().parent / ".local" / "experiences.json"

PLANNING_INSTRUCTIONS = (
    "You are a customer-support Agent that completes the user's task using available tools. "
    "Return a JSON plan with type=plan, a non-empty goal, and a non-empty steps array; "
    "each step must contain description, tool, and arguments. The application executes "
    "only one step, then asks you to replan using the actual tool observation. "
    "Do not reference future tool results. When complete, return a JSON object with "
    "type=final, category, summary, and sources. Cite exactly the tools successfully used. "
    "Never invent tool results."
)


def main() -> int:
    """执行逐步规划任务，并治理通过 final 来源门槛的经验。

    Returns:
        成功时返回 0，输入或配置错误时返回 2，模型或任务失败时返回 1。
    """
    if sys.argv[1:] == ["--demo-governance"]:
        return _run_governance_demo()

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

    experience_store = ExperienceGovernance(EXPERIENCE_PATH)
    try:
        experiences = experience_store.find_relevant(task)
    except ExperienceStorageError as error:
        print(f"Experience memory failed: {error}", file=sys.stderr)
        return 1
    experience_context = render_experiences(experiences)
    if experiences:
        preferred_tool_sequence = experiences[0].tool_sequence
        print_process(
            f"检索到 {len(experiences)} 条相似任务经验；"
            "本次将优先采用最高相关经验的工具顺序="
            + " -> ".join(preferred_tool_sequence)
        )
    else:
        preferred_tool_sequence = ()
        print_process("未找到达到相似度阈值的经验，本次从当前任务开始规划")

    agent = PlanningAgent(max_steps=6)
    registry = ToolRegistry()
    background = registry.descriptions()
    if experience_context:
        background = f"{background}\n\n{experience_context}"
    context_builder = ContextBuilder(
        instructions=PLANNING_INSTRUCTIONS,
        background=background,
    )
    try:
        result = agent.run(
            ModelClient(settings),
            context_builder.build_messages(task),
            registry,
            preferred_tool_sequence=preferred_tool_sequence,
        )
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except (
        FinalResponseValidationError,
        OutputValidationError,
        PlanningLoopError,
        PlanningProtocolError,
        ToolExecutionError,
        ToolProtocolError,
    ) as error:
        print(f"Agent planning failed: {error}", file=sys.stderr)
        return 1

    if result.tool_executions:
        try:
            outcome = experience_store.reconcile_verified(
                task,
                [execution.name for execution in result.tool_executions],
                result.response.sources,
            )
            print_process(f"已治理通过 final 来源校验的通用经验：{outcome}")
        except ExperienceStorageError as error:
            print(f"Experience memory warning: {error}", file=sys.stderr)
    else:
        print_process("本次没有成功的工具轨迹，不提炼可复用经验")

    print(f"Agent planning steps: {result.model_steps}")
    print(f"Summary: {result.response.summary}")
    print(
        "Sources: "
        + (", ".join(result.response.sources) if result.response.sources else "None")
    )
    return 0


def _run_governance_demo() -> int:
    """离线展示经验证据合并、冲突更新和 obsolete 检索过滤。

    Returns:
        演示成功时返回 0。
    """
    task = "Find shipping status for ORD-1001"
    with tempfile.TemporaryDirectory() as temporary_directory:
        store = ExperienceGovernance(Path(temporary_directory) / "experiences.json")
        print("Task family: shipping status")
        print(
            "First verified trace: "
            f"{store.reconcile_verified(task, ['lookup_order'], ['orders'])}"
        )
        print(
            "Repeated evidence: "
            f"{store.reconcile_verified(task, ['lookup_order'], ['orders', 'tracking'])}"
        )
        print(
            "Conflicting verified trace: "
            f"{store.reconcile_verified(task, ['lookup_shipment'], ['tracking'])}"
        )
        active = store.find_relevant("Check shipping status for ORD-1002")
        print(f"Active sequence after conflict: {active[0].tool_sequence}")
        active_id = next(
            record.experience_id
            for record in store.list_records()
            if record.status == "active"
        )
        store.mark_obsolete(active_id)
        print(f"Matches after obsolete: {len(store.find_relevant(task))}")
        print(
            "Retired records: "
            f"{sum(item.status != 'active' for item in store.list_records())}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())