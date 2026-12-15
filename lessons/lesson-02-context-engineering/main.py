import logging
import os
import sys

from app.config import ConfigurationError, Settings
from app.context import ContextBuilder
from app.model import ModelAPIError, ModelClient

CUSTOMER_SUPPORT_INSTRUCTIONS = (
    "You are a helpful customer support assistant. "
    "Answer clearly and do not invent product facts. "
    "Each response must be written in Chinese and contain more than 100 Chinese characters."
)


def main() -> int:
    """构造单次请求上下文，调用模型并输出回答。

    Returns:
        成功时返回 0，输入或配置错误时返回 2，请求失败时返回 1。
    """
    logging.basicConfig(
        level=os.environ.get("LLM_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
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
        answer = ModelClient(settings).complete(
            context_builder.build_messages(user_input)
        )
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1

    print(f"Assistant: {answer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())