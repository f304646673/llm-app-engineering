import os
from dataclasses import dataclass


class ConfigurationError(ValueError):
    """表示 LLM 环境配置缺失或格式无效。"""

    pass


@dataclass(frozen=True)
class Settings:
    """保存调用模型服务所需的配置参数。"""

    api_key: str
    base_url: str
    model: str
    timeout_seconds: int = 60

    @classmethod
    def from_env(cls) -> "Settings":
        """从环境变量读取并校验模型服务配置。

        Returns:
            校验通过的设置对象。

        Raises:
            ConfigurationError: 必需配置缺失或超时时间不是正整数时抛出。
        """
        api_key = os.environ.get("LLM_API_KEY", "").strip()
        model = os.environ.get("LLM_MODEL", "").strip()
        base_url = os.environ.get(
            "LLM_BASE_URL", "https://api.openai.com/v1"
        ).strip().rstrip("/")
        timeout_value = os.environ.get("LLM_TIMEOUT_SECONDS", "30").strip()

        if not api_key:
            raise ConfigurationError("LLM_API_KEY is not set")
        if not model:
            raise ConfigurationError("LLM_MODEL is not set")
        if not base_url:
            raise ConfigurationError("LLM_BASE_URL must not be empty")

        try:
            timeout_seconds = int(timeout_value)
        except ValueError as error:
            raise ConfigurationError(
                "LLM_TIMEOUT_SECONDS must be a positive integer"
            ) from error

        if timeout_seconds <= 0:
            raise ConfigurationError(
                "LLM_TIMEOUT_SECONDS must be a positive integer"
            )

        return cls(
            api_key=api_key,
            base_url=base_url,
            model=model,
            timeout_seconds=timeout_seconds,
        )