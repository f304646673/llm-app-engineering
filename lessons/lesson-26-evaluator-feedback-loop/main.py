import json
import os
import sys

from app.config import ConfigurationError, Settings
from app.context import ContextBudgetError, ContextBuilder
from app.console import configure_logging
from app.evaluation import EvaluationProtocolError, Evaluator, EvaluatorFeedbackLoop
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


class _DemoClient:
    """按顺序返回本地固定响应，供无网络 demo 使用。"""

    def __init__(self, responses):
        """保存本次离线流程的响应队列。

        Args:
            responses: 规划、首稿、评估或修订响应文本列表。
        """
        self.responses = list(responses)

    def complete(self, messages):
        """返回下一条预设文本，不发起网络请求。

        Args:
            messages: 当前阶段实际生成的模型消息。

        Returns:
            响应队列的下一条 JSON 文本。
        """
        return self.responses.pop(0)


def _demo_responses():
    """构造可展示一次独立评估通过的本地规划/评估响应。"""
    return [
        json.dumps(
            {
                "type": "plan",
                "goal": "Find the shipping status for ORD-1001",
                "steps": [
                    {
                        "description": "Look up the requested order",
                        "tool": "lookup_order",
                        "arguments": {"order_id": "ORD-1001"},
                    }
                ],
            }
        ),
        json.dumps(
            {
                "type": "final",
                "category": "shipping",
                "summary": "Order ORD-1001 is shipped; delivery is estimated for 2026-12-18.",
                "sources": ["lookup_order"],
            }
        ),
    ]


def _run_pipeline(task, generator_client, evaluator_client) -> int:
    """运行父课规划与工具流程，再独立评估其结构化答复。

    Args:
        task: 用户请求文本。
        generator_client: 规划与答复修订使用的模型客户端。
        evaluator_client: 只负责评价草稿的独立客户端。

    Returns:
        evaluator 通过且本地来源校验成功时返回 0，否则返回 1。
    """
    context_budget = int(os.environ.get("AGENT_CONTEXT_MAX_CHARS", "8192"))
    planning_agent = PlanningAgent(
        max_steps=6,
        context_budget=context_budget,
        max_corrections=2,
    )
    registry = ToolRegistry()
    context_builder = ContextBuilder(
        instructions=PLANNING_INSTRUCTIONS,
        background=registry.descriptions(),
    )
    planned = planning_agent.run(
        generator_client,
        context_builder.build_messages(task),
        registry,
    )
    evidence = json.dumps(
        [
            {"tool": execution.name, "result": execution.result}
            for execution in planned.tool_executions
        ],
        ensure_ascii=False,
        sort_keys=True,
    )
    loop = EvaluatorFeedbackLoop(
        Evaluator(evaluator_client), generator_client, max_revisions=2
    )
    refined = loop.run(
        task,
        planned.response,
        evidence,
        [execution.name for execution in planned.tool_executions],
    )
    print(f"Agent planning steps: {planned.model_steps}")
    print(f"Planning correction attempts: {planned.correction_attempts}")
    print(f"Evaluator iterations: {len(refined.evaluations)}")
    print(f"Answer revisions: {refined.revision_count}")
    if refined.status != "completed" or refined.response is None:
        latest = refined.evaluations[-1].evaluation
        print(f"Evaluation status: exhausted; findings={latest.findings}")
        return 1
    print(f"Evaluation status: {refined.status}")
    print(f"Summary: {refined.response.summary}")
    print(
        "Sources: "
        + (", ".join(refined.response.sources) if refined.response.sources else "None")
    )
    return 0


def main(argv=None) -> int:
    """执行规划、工具查询和独立评估流程，支持确定性离线 demo。

    Args:
        argv: 可选 CLI 参数；仅接受 `--demo`。

    Returns:
        成功时返回 0，输入/配置错误时返回 2，模型或评估失败时返回 1。
    """
    arguments = list(argv or [])
    if arguments not in ([], ["--demo"]):
        print("Usage: ./run.sh [--demo]", file=sys.stderr)
        return 2
    configure_logging(os.environ.get("LLM_LOG_LEVEL", "INFO").upper())
    if arguments == ["--demo"]:
        task = "Find the shipping status for ORD-1001"
        generator_client = _DemoClient(_demo_responses())
        evaluator_client = _DemoClient(
            [json.dumps({"passed": True, "findings": []})]
        )
        print("[演示] 本地固定响应，不调用模型服务。")
    else:
        task = input("Task: ").strip()
        if not task:
            print("Please enter a task.", file=sys.stderr)
            return 2
        try:
            settings = Settings.from_env()
        except ConfigurationError as error:
            print(f"Configuration error: {error}", file=sys.stderr)
            return 2
        generator_client = ModelClient(settings)
        evaluator_client = ModelClient(settings)

    try:
        return _run_pipeline(task, generator_client, evaluator_client)
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except (
        ContextBudgetError,
        CorrectionLimitError,
        EvaluationProtocolError,
        FinalResponseValidationError,
        OutputValidationError,
        PlanningLoopError,
        PlanningProtocolError,
        ToolExecutionError,
        ToolProtocolError,
        ValueError,
    ) as error:
        print(f"Agent evaluation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))