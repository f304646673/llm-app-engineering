import os
import sys

from app.config import ConfigurationError, Settings
from app.context import ContextBuilder
from app.console import configure_logging
from app.loop import AgentLoop, ToolLoopError
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError
from app.tools import (
    ToolProtocolError,
    ToolRegistry,
    ToolExecutionError,
)
CUSTOMER_SUPPORT_INSTRUCTIONS = (
    "You are a helpful customer support assistant. "
    "Answer clearly and do not invent product facts. "
    "Each response must be written in Chinese and contain more than 100 Chinese characters. "
    'Return only a JSON object with exactly these fields: "category" (non-empty string), '
    '"summary" (non-empty string), and "sources" (array of source ID strings). '
    "Use only source IDs included in the provided product information; use an empty array when none apply. "
    "If order data is required, return one JSON tool request with type=tool_call, "
    'name="lookup_order", and arguments containing order_id. After receiving the tool result, '
    'return a final JSON object with type="final" and the three response fields. You may request '
    "lookup_shipment after lookup_order when tracking information is needed; base each next action on the previous tool result. "
    "The application allows at most 3 model steps, including the final response."
)


def main() -> int:
    """执行单次有界工具循环并展示结构化答复。

    Returns:
        成功时返回 0，输入或配置错误时返回 2，模型/循环失败时返回 1。
    """
    configure_logging(os.environ.get("LLM_LOG_LEVEL", "INFO").upper())
    try:
        settings = Settings.from_env()
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2

    user_input = input("You: ").strip()
    if not user_input:
        print("Please enter a message.", file=sys.stderr)
        return 2

    tool_registry = ToolRegistry(secret=settings.api_key)
    agent_loop = AgentLoop(max_steps=3)
    context_builder = ContextBuilder(
        instructions=CUSTOMER_SUPPORT_INSTRUCTIONS,
        background=(
            "Support hours are Monday to Friday, 9 AM to 5 PM.\n"
            + tool_registry.descriptions()
        ),
    )
    try:
        run_result = agent_loop.run(
            ModelClient(settings),
            context_builder.build_messages(user_input),
            tool_registry,
        )
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except (OutputValidationError, ToolProtocolError, ToolExecutionError, ToolLoopError) as error:
        print(f"Agent loop failed: {error}", file=sys.stderr)
        return 1

    print(f"Agent steps: {run_result.model_steps}")
    print(f"Category: {run_result.response.category}")
    print(f"Summary: {run_result.response.summary}")
    print(
        f"Sources: {', '.join(run_result.response.sources) if run_result.response.sources else 'None'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())