import json
import sys
from typing import Mapping, Sequence

_PROCESS_COLOR = "\033[35m"
_RESET_COLOR = "\033[0m"


def _redact(message: str, secret: str) -> str:
    """从流程输出文本中遮盖凭据。

    Args:
        message: 即将输出的文本。
        secret: 需要遮盖的凭据；空字符串不执行替换。

    Returns:
        已遮盖凭据的文本。
    """
    return message.replace(secret, "[REDACTED]") if secret else message


def print_process(message: str, secret: str = "") -> None:
    """将流程事件立即输出到标准输出。

    Args:
        message: 当前阶段及其可观察数据。
        secret: 可选的凭据文本，输出前会被遮盖。
    """
    color = _PROCESS_COLOR if sys.stdout.isatty() else ""
    reset = _RESET_COLOR if color else ""
    print(f"{color}[流程] {_redact(message, secret)}{reset}", flush=True)


def print_context(
    step: int,
    messages: Sequence[Mapping[str, str]],
    secret: str = "",
) -> None:
    """按实际发送顺序逐条展示模型请求上下文。

    Args:
        step: 当前模型请求序号。
        messages: 已按发送顺序整理完成的消息序列。
        secret: 可选的凭据文本，输出前会被遮盖。
    """
    print_process(f"第 {step} 次 LLM 上下文组装完成，消息数={len(messages)}", secret)
    for index, message in enumerate(messages, start=1):
        content = json.dumps(message.get("content", ""), ensure_ascii=False)
        print_process(
            f"第 {step} 次 LLM 上下文消息[{index}/{len(messages)}] "
            f"role={message.get('role', 'unknown')} content={content}",
            secret,
        )
