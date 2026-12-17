import logging
import os
import sys

from app.config import ConfigurationError, Settings
from app.loop import ToolLoopError
from app.console import configure_logging
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError
from app.tools import ToolExecutionError, ToolProtocolError, ToolRegistry
from app.workflow import (
    MissingOrderResultError,
    RefundWorkflow,
    WorkflowTransitionError,
)

def main() -> int:
    """执行一笔退款调查并展示状态机的确定性决定。

    Returns:
        成功时返回 0，配置或输入错误时返回 2，调查失败时返回 1。
    """
    configure_logging(os.environ.get("LLM_LOG_LEVEL", "INFO").upper())
    try:
        settings = Settings.from_env()
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2

    order_id = input("Order ID: ").strip()
    if not order_id:
        print("Please enter an order ID.", file=sys.stderr)
        return 2
    unused_answer = input("Was the item unused? [yes/no]: ").strip().lower()
    if unused_answer not in {"yes", "no"}:
        print("Please answer yes or no.", file=sys.stderr)
        return 2

    tool_registry = ToolRegistry(secret=settings.api_key)
    workflow = RefundWorkflow(max_steps=3)
    try:
        decision = workflow.run(
            ModelClient(settings),
            tool_registry,
            order_id,
            item_unused=unused_answer == "yes",
        )
    except (
        ModelAPIError,
        MissingOrderResultError,
        OutputValidationError,
        ToolExecutionError,
        ToolLoopError,
        ToolProtocolError,
        WorkflowTransitionError,
    ) as error:
        print(f"Refund workflow failed: {error}", file=sys.stderr)
        return 1

    status = "APPROVED" if decision.approved else "REJECTED"
    state_path = " -> ".join(
        f"{state.value}（{state.display_name}）" for state in decision.state_history
    )
    print(f"Refund decision: {status}")
    print(f"Reason: {decision.reason}")
    print(f"State path: {state_path}")
    print(f"Investigation model steps: {decision.model_steps}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())