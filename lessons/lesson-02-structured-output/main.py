import os
import sys

from app.config import ConfigurationError, Settings
from app.context import ContextBuilder
from app.console import configure_logging
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError, parse_response

CUSTOMER_SUPPORT_INSTRUCTIONS = (
    "You are a helpful customer support assistant. "
    "Answer clearly and do not invent product facts. "
    "Each response must be written in Chinese and contain more than 100 Chinese characters. "
    'Return only a JSON object with exactly these fields: "category" (non-empty string), '
    '"summary" (non-empty string), and "sources" (array of source ID strings). '
    "Use an empty sources array when no external source is provided."
)

def main() -> int:
    """沿用 Lesson 01 的单次请求流程并展示校验后的结构化结果。

    Returns:
        成功时返回 0，配置或输入错误时返回 2，模型或输出校验失败时返回 1。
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

    context_builder = ContextBuilder(
        instructions=CUSTOMER_SUPPORT_INSTRUCTIONS,
        background="Support hours are Monday to Friday, 9 AM to 5 PM.",
    )
    try:
        raw_response = ModelClient(settings).complete(
            context_builder.build_messages(user_input)
        )
        response = parse_response(raw_response)
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except OutputValidationError as error:
        print(f"Invalid structured response: {error}", file=sys.stderr)
        return 1

    print(f"Category: {response.category}")
    print(f"Summary: {response.summary}")
    print(f"Sources: {', '.join(response.sources) if response.sources else 'None'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())