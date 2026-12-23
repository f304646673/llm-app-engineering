import json
from dataclasses import dataclass
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from app.model import ModelClient
from app.output import OutputValidationError, SupportResponse
from app.tools.protocol import ToolCallRequest, ToolProtocolError, parse_model_action
from app.tools.registry import ToolRegistry


@dataclass(frozen=True)
class ToolExecution:
    """保存一次工具调用的名称和结构化结果。"""

    name: str
    result: Dict[str, object]


class ToolCallRejected(ToolProtocolError):
    """表示人工审核拒绝了当前工具调用。"""


def complete_with_one_tool(
    client: ModelClient,
    messages: Sequence[Mapping[str, str]],
    registry: ToolRegistry,
    reviewer: Optional[
        Callable[[ToolCallRequest], Optional[ToolCallRequest]]
    ] = None,
) -> Tuple[SupportResponse, List[ToolExecution]]:
    """执行零次或一次工具调用，可在执行前由审核回调批准。

    Args:
        client: 返回模型文本的客户端。
        messages: 已组装好的当前请求上下文。
        registry: 提供白名单工具的注册表。
        reviewer: 可选的人审回调；返回 None 表示拒绝。

    Returns:
        最终结构化响应和本轮实际执行的工具调用。

    Raises:
        ToolProtocolError: 模型提出多于一次工具调用或协议无效时抛出。
        ToolCallRejected: reviewer 拒绝工具调用时抛出。
        OutputValidationError: 最终模型响应不符合既定结构时抛出。
        ToolExecutionError: 工具名称或参数不合法时抛出。
        ModelAPIError: 模型调用失败时由客户端抛出。
    """
    raw_action = client.complete(messages)
    action = parse_model_action(raw_action)
    if isinstance(action, SupportResponse):
        return action, []

    if reviewer is not None:
        reviewed_action = reviewer(action)
        if reviewed_action is None:
            raise ToolCallRejected("tool call rejected by reviewer")
        if (
            not isinstance(reviewed_action, ToolCallRequest)
            or reviewed_action.name != action.name
        ):
            raise ToolProtocolError("reviewer must preserve the proposed tool name")
        action = reviewed_action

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