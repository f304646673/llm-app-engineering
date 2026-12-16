import json
from dataclasses import dataclass
from typing import List


class OutputValidationError(ValueError):
    """表示模型响应不是约定的客服 JSON 结构。"""


@dataclass(frozen=True)
class SupportResponse:
    """保存校验通过的客服分类、摘要和来源列表。"""

    category: str
    summary: str
    sources: List[str]


def parse_response(raw_response: str) -> SupportResponse:
    """解析并严格校验客服 JSON 响应。

    Args:
        raw_response: 模型返回的 JSON 文本。

    Returns:
        字段和类型均符合约定的客服响应对象。

    Raises:
        OutputValidationError: JSON 无效、字段不符或字段内容无效时抛出。
    """
    if not isinstance(raw_response, str):
        raise OutputValidationError("response must be text")
    try:
        payload = json.loads(raw_response)
    except json.JSONDecodeError as error:
        raise OutputValidationError("response must contain valid JSON") from error

    if not isinstance(payload, dict):
        raise OutputValidationError("response must be a JSON object")
    expected_fields = {"category", "summary", "sources"}
    if set(payload) != expected_fields:
        missing = sorted(expected_fields - set(payload))
        extra = sorted(set(payload) - expected_fields)
        details = []
        if missing:
            details.append(f"missing fields: {', '.join(missing)}")
        if extra:
            details.append(f"unexpected fields: {', '.join(extra)}")
        raise OutputValidationError("; ".join(details))

    category = payload["category"]
    summary = payload["summary"]
    sources = payload["sources"]
    if not isinstance(category, str) or not category.strip():
        raise OutputValidationError("category must be a non-empty string")
    if not isinstance(summary, str) or not summary.strip():
        raise OutputValidationError("summary must be a non-empty string")
    if not isinstance(sources, list) or any(
        not isinstance(source, str) or not source.strip() for source in sources
    ):
        raise OutputValidationError("sources must be an array of non-empty strings")

    return SupportResponse(
        category=category.strip(),
        summary=summary.strip(),
        sources=[source.strip() for source in sources],
    )