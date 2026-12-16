import json
from dataclasses import dataclass
from typing import Dict, List, Mapping, Sequence, Tuple

from app.model import ModelClient
from app.output import OutputValidationError, SupportResponse
from app.tools.protocol import ToolCallRequest, ToolProtocolError, parse_model_action
from app.tools.registry import ToolRegistry


@dataclass(frozen=True)
class ToolExecution:
    """保存一次工具调用的名称和结构化结果。"""

    name: str
    result: Dict[str, object]


def complete_with_one_tool(
    client: ModelClient,
    messages: Sequence[Mapping[str, str]],
    registry: ToolRegistry,
) -> Tuple[SupportResponse, List[ToolExecution]]:
    """执行零次或一次工具调用，并校验最终客服响应。

    Args:
        client: 返回模型文本的客户端。
        messages: 已组装好的当前请求上下文。
        registry: 提供白名单工具的注册表。

    Returns:
        最终结构化响应和本轮实际执行的工具调用。

    Raises:
        ToolProtocolError: 模型提出多于一次工具调用或协议无效时抛出。
        OutputValidationError: 最终模型响应不符合既定结构时抛出。
        ToolExecutionError: 工具名称或参数不合法时抛出。
        ModelAPIError: 模型调用失败时由客户端抛出。
    """
    raw_action = client.complete(messages)
    action = parse_model_action(raw_action)
    if isinstance(action, SupportResponse):
        return action, []

    result = registry.execute(action.name, action.arguments)
    follow_up_messages = [dict(message) for message in messages]
    follow_up_messages.extend(
        [
            {"role": "assistant", "content": raw_action},
            {
                "role": "user",
                "content": (
                    f"Tool result for {action.name}: "
                    f"{json.dumps(result, ensure_ascii=False, sort_keys=True)}"
                ),
            },
        ]
    )
    final_action = parse_model_action(client.complete(follow_up_messages))
    if isinstance(final_action, ToolCallRequest):
        raise ToolProtocolError("only one tool call is allowed per user turn")
    return final_action, [ToolExecution(name=action.name, result=result)]