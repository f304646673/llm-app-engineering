import logging
import os
import sys

from app.config import ConfigurationError, Settings
from app.model import ModelAPIError, ModelClient


def main() -> int:
    """读取一条用户消息，调用模型并输出回答。

    Returns:
        成功时返回 0，配置错误时返回 2，请求失败时返回 1。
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

    prompt = input("You: ").strip()
    if not prompt:
        print("Please enter a message.", file=sys.stderr)
        return 2

    try:
        answer = ModelClient(settings).complete(
            [{"role": "user", "content": prompt}]
        )
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1

    print(f"Assistant: {answer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())