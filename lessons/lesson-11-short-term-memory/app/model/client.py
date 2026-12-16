import json
import logging
import time
import urllib.error
import urllib.request
from typing import Any, Mapping, Sequence

from app.config import Settings
from app.console import (
    print_context,
    print_model_response,
    print_process,
    print_request_body,
    print_response_body,
)

logger = logging.getLogger(__name__)


def _redact_secret(value: Any, secret: str) -> Any:
    """递归替换日志数据中出现的凭据文本。

    Args:
        value: 待处理的字符串、列表、字典或其他数据。
        secret: 需要从日志内容中遮盖的凭据。

    Returns:
        结构相同且已遮盖凭据的新数据。
    """
    if isinstance(value, str):
        return value.replace(secret, "[REDACTED]")
    if isinstance(value, list):
        return [_redact_secret(item, secret) for item in value]
    if isinstance(value, dict):
        return {
            key: _redact_secret(item, secret)
            for key, item in value.items()
        }
    return value


class ModelAPIError(RuntimeError):
    """表示模型服务请求失败或响应内容无效。"""

    pass


class ModelClient:
    """向兼容 OpenAI Chat Completions 的模型服务发送请求。"""

    def __init__(self, settings: Settings):
        """初始化客户端。

        Args:
            settings: 模型服务地址、凭据、模型名称和超时配置。
        """
        self.settings = settings
        self._request_count = 0

    def complete(self, messages: Sequence[Mapping[str, str]]) -> str:
        """发送对话消息并返回模型生成的文本。

        Args:
            messages: 包含角色和文本内容的消息序列。

        Returns:
            模型回复的文本内容。

        Raises:
            ModelAPIError: 网络请求失败或响应缺少有效文本内容时抛出。
        """
        started_at = time.monotonic()
        self._request_count += 1
        message_list = list(messages)
        request_data = {"model": self.settings.model, "messages": message_list}
        request_json = json.dumps(request_data, ensure_ascii=False)
        url = f"{self.settings.base_url}/chat/completions"
        payload = request_json.encode("utf-8")
        request = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {self.settings.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        print_context(self._request_count, message_list, self.settings.api_key)
        print_request_body(self._request_count, request_data, self.settings.api_key)
        print_process(
            f"第 {self._request_count} 次 LLM 请求开始 model={self.settings.model} "
            f"timeout_seconds={self.settings.timeout_seconds}",
            self.settings.api_key,
        )
        logger.info(
            "LLM 请求开始 model=%s endpoint=chat/completions timeout_seconds=%d message_count=%d",
            self.settings.model,
            self.settings.timeout_seconds,
            len(message_list),
        )

        response_body_text = ""
        try:
            with urllib.request.urlopen(
                request, timeout=self.settings.timeout_seconds
            ) as response:
                response_body_text = response.read().decode("utf-8", errors="replace")
                response_data = json.loads(response_body_text)
        except urllib.error.HTTPError as error:
            error_body = error.read().decode("utf-8", errors="replace")
            print_response_body(
                self._request_count,
                error_body,
                self.settings.api_key,
            )
            details = _redact_secret(
                error_body,
                self.settings.api_key,
            )
            logger.warning(
                "LLM 请求失败 model=%s http_status=%d elapsed_seconds=%.3f",
                self.settings.model,
                error.code,
                time.monotonic() - started_at,
            )
            raise ModelAPIError(
                f"Model API returned HTTP {error.code}: {details}"
            ) from error
        except urllib.error.URLError as error:
            logger.warning(
                "LLM 请求失败 model=%s error_type=%s elapsed_seconds=%.3f",
                self.settings.model,
                type(error.reason).__name__,
                time.monotonic() - started_at,
            )
            raise ModelAPIError(f"Could not reach model API: {error.reason}") from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            print_response_body(
                self._request_count,
                response_body_text,
                self.settings.api_key,
            )
            logger.warning(
                "LLM 响应解析失败 model=%s error_type=%s elapsed_seconds=%.3f",
                self.settings.model,
                type(error).__name__,
                time.monotonic() - started_at,
            )
            raise ModelAPIError("Model API returned invalid JSON") from error
        else:
            print_response_body(
                self._request_count,
                response_data,
                self.settings.api_key,
            )

        try:
            content = response_data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            logger.warning(
                "LLM 响应缺少文本内容 model=%s elapsed_seconds=%.3f",
                self.settings.model,
                time.monotonic() - started_at,
            )
            raise ModelAPIError("Model API response has no message content") from error

        if not isinstance(content, str):
            logger.warning(
                "LLM 响应内容类型无效 model=%s content_type=%s elapsed_seconds=%.3f",
                self.settings.model,
                type(content).__name__,
                time.monotonic() - started_at,
            )
            raise ModelAPIError("Model API message content must be text")
        print_model_response(
            self._request_count,
            content,
            self.settings.api_key,
        )
        logger.info(
            "LLM 请求完成 model=%s elapsed_seconds=%.3f response_chars=%d",
            self.settings.model,
            time.monotonic() - started_at,
            len(content),
        )
        return content