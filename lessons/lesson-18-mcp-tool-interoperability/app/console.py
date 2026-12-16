import json
import logging
import sys
from typing import Mapping, Sequence

_CONTEXT_COLOR = "\033[36m"
_RESPONSE_COLOR = "\033[32m"
_PROCESS_COLOR = "\033[35m"
_INFO_COLOR = "\033[34m"
_RESET_COLOR = "\033[0m"


class _InfoColorFormatter(logging.Formatter):
    """仅在 TTY 上为 INFO 级 Python 日志添加统一蓝色。"""

    def __init__(self, fmt: str, stream: object):
        """初始化格式模板及其实际输出流。

        Args:
            fmt: Python logging 格式字符串。
            stream: 日志处理器的输出流，用于判断是否为 TTY。
        """
        super().__init__(fmt)
        self.stream = stream

    def format(self, record: logging.LogRecord) -> str:
        """格式化日志，并仅在 TTY 上为 INFO 记录着色。

        Args:
            record: 待格式化的 Python logging 记录。

        Returns:
            普通文本或带蓝色 ANSI 控制码的日志行。
        """
        message = super().format(record)
        isatty = getattr(self.stream, "isatty", None)
        if record.levelno != logging.INFO or not callable(isatty) or not isatty():
            return message
        return f"{_INFO_COLOR}{message}{_RESET_COLOR}"


def configure_logging(level: str = "INFO") -> None:
    """配置课程 Python 日志，并统一 INFO 级记录的 TTY 颜色。

    Args:
        level: 根 logger 的最低输出级别名称。

    Returns:
        None.
    """
    log_format = "%(asctime)s %(levelname)s %(name)s: %(message)s"
    logging.basicConfig(level=level, format=log_format)
    for handler in logging.getLogger().handlers:
        handler.setFormatter(
            _InfoColorFormatter(log_format, getattr(handler, "stream", None))
        )


def _redact(message: str, secret: str) -> str:
    """从流程输出文本中遮盖凭据。

    Args:
        message: 即将输出的文本。
        secret: 需要遮盖的凭据；空字符串不执行替换。

    Returns:
        已遮盖凭据的文本。
    """
    return message.replace(secret, "[REDACTED]") if secret else message


def _print_colored(label: str, message: str, color_code: str, secret: str) -> None:
    """按终端类型着色并立即输出一条日志。

    Args:
        label: 日志类别标签。
        message: 需要输出的结构化文本。
        color_code: TTY 使用的 ANSI 前景色代码。
        secret: 可选的凭据文本，输出前会被遮盖。
    """
    color = color_code if sys.stdout.isatty() else ""
    reset = _RESET_COLOR if color else ""
    print(f"{color}{label} {_redact(message, secret)}{reset}", flush=True)


def print_process(message: str, secret: str = "") -> None:
    """将普通流程事件立即输出到标准输出。

    Args:
        message: 当前阶段及其可观察数据。
        secret: 可选的凭据文本，输出前会被遮盖。
    """
    _print_colored("[流程]", message, _PROCESS_COLOR, secret)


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
    _print_colored(
        "[LLM上下文]",
        f"第 {step} 次 LLM 上下文组装完成，消息数={len(messages)}",
        _CONTEXT_COLOR,
        secret,
    )
    for index, message in enumerate(messages, start=1):
        content = json.dumps(message.get("content", ""), ensure_ascii=False)
        _print_colored(
            "[LLM上下文]",
            f"第 {step} 次 LLM 上下文消息[{index}/{len(messages)}] "
            f"role={message.get('role', 'unknown')} content={content}",
            _CONTEXT_COLOR,
            secret,
        )


def print_model_response(step: int, content: str, secret: str = "") -> None:
    """以独立颜色输出 ModelClient 归一后的模型文本。

    Args:
        step: 当前模型请求序号。
        content: ModelClient 提取出的响应文本。
        secret: 可选的凭据文本，输出前会被遮盖。
    """
    serialized_content = json.dumps(content, ensure_ascii=False)
    _print_colored(
        "[LLM响应]",
        f"第 {step} 次 LLM 响应 content={serialized_content}",
        _RESPONSE_COLOR,
        secret,
    )


def _print_llm_body(
    label: str,
    description: str,
    body: object,
    color_code: str,
    secret: str,
) -> None:
    """将模型 HTTP JSON body 按缩进格式实时输出。

    Args:
        label: 日志类别标签。
        description: 请求体或返回体的说明。
        body: 实际发送或收到的 JSON 数据。
        color_code: TTY 使用的 ANSI 前景色代码。
        secret: 需要遮盖的凭据。

    Returns:
        None.
    """
    if isinstance(body, str):
        try:
            parsed_body = json.loads(body)
        except json.JSONDecodeError:
            serialized_body = body
        else:
            serialized_body = json.dumps(parsed_body, ensure_ascii=False, indent=2)
    else:
        serialized_body = json.dumps(body, ensure_ascii=False, indent=2)
    _print_colored(
        label,
        f"{description}:\n{serialized_body}",
        color_code,
        secret,
    )


def print_request_body(step: int, body: object, secret: str = "") -> None:
    """输出即将发送给模型服务的完整 HTTP JSON 请求体。

    Args:
        step: 当前模型请求序号。
        body: 实际用于构造 HTTP 请求的 JSON 数据。
        secret: 可选的凭据文本，输出前会被遮盖。

    Returns:
        None.
    """
    _print_llm_body(
        "[LLM请求体]",
        f"第 {step} 次 LLM HTTP 请求体",
        body,
        _CONTEXT_COLOR,
        secret,
    )


def print_response_body(step: int, body: object, secret: str = "") -> None:
    """输出模型服务返回的完整 HTTP body。

    Args:
        step: 当前模型请求序号。
        body: 实际收到的 JSON 数据或无法解析时的原始文本。
        secret: 可选的凭据文本，输出前会被遮盖。

    Returns:
        None.
    """
    _print_llm_body(
        "[LLM返回体]",
        f"第 {step} 次 LLM HTTP 返回体",
        body,
        _RESPONSE_COLOR,
        secret,
    )
