import os
import sys
import tempfile
from pathlib import Path

from app.config import ConfigurationError, Settings
from app.context import ContextBudgetError, ContextBuilder
from app.console import configure_logging, print_process
from app.feedback import CorrectionLimitError, FinalResponseValidationError
from app.memory import ExperienceGovernance, ExperienceStorageError, render_experiences
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError
from app.planning import PlanningAgent, PlanningLoopError, PlanningProtocolError
from app.tools import ToolExecutionError, ToolProtocolError, ToolRegistry

EXPERIENCE_PATH = Path(__file__).resolve().parent / ".local" / "experiences.json"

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
        print_process(f"检索到 {len(experiences)} 条相似任务经验，将作为待验证参考加入上下文")
    else:
        print_process("未找到达到相似度阈值的经验，本次从当前任务开始规划")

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
    background = tool_registry.descriptions()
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


def _run_governance_demo() -> int:
    """离线展示经验证据合并、冲突更新和 obsolete 检索过滤。

    Returns:
        演示成功时返回 0。
    """
    task = "Find shipping status for ORD-1001"
    with tempfile.TemporaryDirectory() as temporary_directory:
        store = ExperienceGovernance(Path(temporary_directory) / "experiences.json")
        print("Task family: shipping status")
        print(f"First verified trace: {store.reconcile_verified(task, ['lookup_order'], ['orders'])}")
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
            record.experience_id for record in store.list_records() if record.status == "active"
        )
        store.mark_obsolete(active_id)
        print(f"Matches after obsolete: {len(store.find_relevant(task))}")
        print(f"Retired records: {sum(item.status != 'active' for item in store.list_records())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())