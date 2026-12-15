import json
from dataclasses import dataclass
from typing import Dict, Union

from app.output import OutputValidationError, SupportResponse, parse_response


class ToolProtocolError(ValueError):
    """表示模型返回的工具调用协议无效。"""


@dataclass(frozen=True)
class ToolCallRequest:
    """保存经过基本格式识别的工具名称和参数。"""

    name: str
    arguments: Dict[str, object]


def parse_model_action(raw_response: str) -> Union[ToolCallRequest, SupportResponse]:
    """解析单次工具请求或最终客服响应。

    Args:
        raw_response: 模型返回的 JSON 文本。

    Returns:
        工具调用请求或已验证的最终客服响应。

    Raises:
        ToolProtocolError: 工具调用类型、字段集合或请求结构无效时抛出。
        OutputValidationError: 最终响应不符合 Lesson 07 契约时抛出。
    """
    if not isinstance(raw_response, str):
        raise ToolProtocolError("model action must be text")
    try:
        payload = json.loads(raw_response)
    except json.JSONDecodeError:
        return parse_response(raw_response)

    if not isinstance(payload, dict):
        return parse_response(raw_response)

    action_type = payload.get("type")
    if action_type == "tool_call":
        if set(payload) != {"type", "name", "arguments"}:
            raise ToolProtocolError("tool call must contain type, name, and arguments")
        name = payload["name"]
        arguments = payload["arguments"]
        if not isinstance(name, str) or not name.strip():
            raise ToolProtocolError("tool name must be a non-empty string")
        if not isinstance(arguments, dict):
            raise ToolProtocolError("tool arguments must be a JSON object")
        return ToolCallRequest(name=name.strip(), arguments=arguments)

    expected_fields = {"category", "summary", "sources"}
    if action_type == "final":
        if set(payload) != expected_fields | {"type"}:
            raise ToolProtocolError("final action has unexpected or missing fields")
        final_payload = {key: payload[key] for key in expected_fields}
        return parse_response(json.dumps(final_payload, ensure_ascii=False))

    if action_type is None and set(payload) == expected_fields:
        return parse_response(raw_response)
    raise ToolProtocolError("action type must be tool_call or final")