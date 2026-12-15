import json
import sys
from typing import Mapping, Sequence

_PROCESS_COLOR = "\033[35m"
_RESET_COLOR = "\033[0m"


def print_process(message: str) -> None:
    """将 Agent 处理过程立即输出到终端。

    Args:
        message: 当前阶段及其可观察数据。
    """
    color = _PROCESS_COLOR if sys.stdout.isatty() else ""
    reset = _RESET_COLOR if color else ""
    print(f"{color}[流程] {message}{reset}", flush=True)


def print_context(step: int, messages: Sequence[Mapping[str, str]]) -> None:
    """逐条展示当前即将发送给模型的上下文消息。

    Args:
        step: 当前模型请求轮次。
        messages: 已按发送顺序整理完成的消息序列。
    """
    print_process(f"第 {step} 次 LLM 上下文组装完成，消息数={len(messages)}")
    for index, message in enumerate(messages, start=1):
        content = json.dumps(message.get("content", ""), ensure_ascii=False)
        print_process(
            f"第 {step} 次 LLM 上下文消息[{index}/{len(messages)}] "
            f"role={message.get('role', 'unknown')} content={content}"
        )