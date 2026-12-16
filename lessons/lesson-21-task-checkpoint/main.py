import json
import os
import sys
import tempfile
import uuid
from pathlib import Path

from app.checkpoint import CheckpointError, CheckpointPaused, CheckpointStore
from app.config import ConfigurationError, Settings
from app.context import ContextBudgetError, ContextBuilder
from app.console import configure_logging, print_process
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
CHECKPOINT_DIR = Path(__file__).resolve().parent / ".local" / "checkpoints"


class _DemoClient:
    """提供离线演示使用的固定计划与最终答复。"""

    def __init__(self, responses):
        """初始化有序响应队列。

        Args:
            responses: 模拟模型请求要返回的 JSON 文本列表。
        """
        self.responses = list(responses)

    def complete(self, messages):
        """返回下一条确定性演示响应。

        Args:
            messages: 规划 Agent 实际组装的消息上下文。

        Returns:
            响应队列的下一条文本。
        """
        return self.responses.pop(0)


class _DemoRegistry(ToolRegistry):
    """统计离线演示中的工具执行次数。"""

    def __init__(self):
        """初始化内置工具和调用计数。"""
        super().__init__()
        self.execution_count = 0

    def execute(self, name, arguments):
        """执行父类工具并累加实际调用次数。

        Args:
            name: 注册工具名称。
            arguments: 经过模型协议解析的工具参数。

        Returns:
            注册工具的结构化执行结果。
        """
        result = super().execute(name, arguments)
        self.execution_count += 1
        return result


def _run_checkpoint_demo() -> int:
    """离线模拟工具成功后暂停、进程重建和 checkpoint 恢复。

    Returns:
        演示成功时返回 0。
    """
    task_id = "demo-delivery-1001"
    messages = [
        {"role": "system", "content": "Use registered tools and cite their results."},
        {"role": "user", "content": "Find shipping status for ORD-1001"},
    ]
    plan = json.dumps(
        {
            "type": "plan",
            "goal": "Find shipping status for ORD-1001",
            "steps": [
                {
                    "description": "Look up the order",
                    "tool": "lookup_order",
                    "arguments": {"order_id": "ORD-1001"},
                }
            ],
        }
    )
    final = json.dumps(
        {
            "type": "final",
            "category": "shipping",
            "summary": "The parcel is in transit.",
            "sources": ["lookup_order"],
        }
    )
    registry = _DemoRegistry()
    with tempfile.TemporaryDirectory() as temporary_directory:
        store = CheckpointStore(Path(temporary_directory))
        agent = PlanningAgent(max_steps=4)
        try:
            agent.run(
                _DemoClient([plan]),
                messages,
                registry,
                checkpoint_store=store,
                task_id=task_id,
                pause_after_tools=1,
            )
        except CheckpointPaused:
            print(f"Paused after successful tool; task_id={task_id}")
        checkpoint = store.load(task_id)
        print(f"Saved observations: {len(checkpoint.observations)}")
        print("Restarting Agent and resuming from the saved checkpoint.")
        result = PlanningAgent(max_steps=4).run(
            _DemoClient([final]),
            checkpoint.original_messages,
            registry,
            checkpoint_store=store,
            task_id=task_id,
        )
        print(f"Final summary: {result.response.summary}")
        print(f"Tool execution count: {registry.execution_count}")
        print(f"Checkpoint status: {store.load(task_id).status}")
    return 0


def main(argv=None) -> int:
    """运行可暂停恢复的规划任务并支持配置当前进程的上下文预算。

    Returns:
        正常退出时返回 0，配置错误时返回 2。
    """
    arguments = list(argv or [])
    if arguments == ["--demo-checkpoint"]:
        return _run_checkpoint_demo()
    resume_task_id = None
    if arguments:
        if len(arguments) != 2 or arguments[0] != "--resume":
            print("Usage: ./run.sh [--resume TASK_ID | --demo-checkpoint]", file=sys.stderr)
            return 2
        resume_task_id = arguments[1]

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
    checkpoint_store = CheckpointStore(CHECKPOINT_DIR)

    if resume_task_id is not None:
        try:
            checkpoint = checkpoint_store.load(resume_task_id)
            if checkpoint.status != "running":
                raise CheckpointError("completed checkpoint cannot be resumed")
            result = planning_agent.run(
                ModelClient(settings),
                checkpoint.original_messages,
                tool_registry,
                checkpoint_store=checkpoint_store,
                task_id=resume_task_id,
            )
        except ModelAPIError as error:
            print(f"Model request failed: {error}", file=sys.stderr)
            return 1
        except (
            CheckpointError,
            ContextBudgetError,
            OutputValidationError,
            PlanningLoopError,
            PlanningProtocolError,
            ToolExecutionError,
            ToolProtocolError,
        ) as error:
            print(f"Agent planning failed: {error}", file=sys.stderr)
            return 1
        _print_result(result)
        return 0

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

        task_id = uuid.uuid4().hex
        print_process(f"Checkpoint task ID: {task_id}")
        try:
            result = planning_agent.run(
                ModelClient(settings),
                context_builder.build_messages(command),
                tool_registry,
                checkpoint_store=checkpoint_store,
                task_id=task_id,
            )
        except ModelAPIError as error:
            print(f"Model request failed: {error}", file=sys.stderr)
            continue
        except (
            ContextBudgetError,
            CheckpointError,
            OutputValidationError,
            PlanningLoopError,
            PlanningProtocolError,
            ToolExecutionError,
            ToolProtocolError,
        ) as error:
            print(f"Agent planning failed: {error}", file=sys.stderr)
            continue

        _print_result(result)

    return 0


def _print_result(result) -> None:
    """展示已完成规划任务的执行与压缩摘要。

    Args:
        result: PlanningAgent 返回的运行结果。
    """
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


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))