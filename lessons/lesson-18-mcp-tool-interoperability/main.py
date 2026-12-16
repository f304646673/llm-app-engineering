import os
import sys

from app.config import ConfigurationError, Settings
from app.context import ContextBuilder
from app.console import configure_logging, print_process
from app.model import ModelAPIError, ModelClient
from app.mcp.testing import create_local_adapter
from app.output import OutputValidationError
from app.tools import (
    ToolCatalog,
    ToolExecutionError,
    ToolProtocolError,
    ToolRegistry,
    complete_with_one_tool,
)
CUSTOMER_SUPPORT_INSTRUCTIONS = (
    "You are a helpful customer support assistant. "
    "Answer clearly and do not invent product facts. "
    "Each response must be written in Chinese and contain more than 100 Chinese characters. "
    'Return only a JSON object with exactly these fields: "category" (non-empty string), '
    '"summary" (non-empty string), and "sources" (array of source ID strings). '
    "Use an empty sources array when no external source is provided. "
    "Use only tools listed in the task-specific Background. If a tool is needed, return one "
    "JSON tool request with type=tool_call, a discovered tool name, and its documented arguments. "
    "After receiving the tool result, "
    'return a final JSON object with type="final" and the three response fields. Do not request another tool. '
)


def main() -> int:
    """沿用 Lesson 02 的单次请求并允许执行一次白名单工具。

    Returns:
        成功时返回 0，配置或输入错误时返回 2，模型或动作失败时返回 1。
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

    mcp_adapter, _ = create_local_adapter()
    tool_catalog = ToolCatalog(mcp_adapter.list_tools())
    candidates = tool_catalog.discover(user_input)
    candidate_names = [tool.name for tool in candidates]
    print_process(f"根据任务发现候选工具：{candidate_names}", settings.api_key)
    tool_registry = mcp_adapter
    context_builder = ContextBuilder(
        instructions=CUSTOMER_SUPPORT_INSTRUCTIONS,
        background=(
            "Support hours are Monday to Friday, 9 AM to 5 PM.\n"
            + mcp_adapter.descriptions(candidate_names)
        ),
    )
    try:
        response, _ = complete_with_one_tool(
            ModelClient(settings),
            context_builder.build_messages(user_input),
            tool_registry,
        )
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except (OutputValidationError, ToolProtocolError, ToolExecutionError) as error:
        print(f"Invalid model action: {error}", file=sys.stderr)
        return 1

    print(f"Category: {response.category}")
    print(f"Summary: {response.summary}")
    print(f"Sources: {', '.join(response.sources) if response.sources else 'None'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())