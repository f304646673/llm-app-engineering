import json
from dataclasses import dataclass
from typing import List, Mapping, Sequence

from app.console import print_context, print_process
from app.model import ModelClient
from app.output import SupportResponse
from app.tools import (
    ToolCallRequest,
    ToolExecution,
    ToolExecutionError,
    ToolProtocolError,
    ToolRegistry,
    parse_model_action,
)


class ToolLoopError(RuntimeError):
    """表示 Agent Loop 达到决策步数上限。"""


@dataclass(frozen=True)
class AgentRunResult:
    """保存 Agent Loop 的最终响应、工具轨迹和模型步数。"""

    response: SupportResponse
    tool_executions: List[ToolExecution]
    model_steps: int


class AgentLoop:
    """在有限模型决策轮数内执行工具并获取结构化最终响应。"""

    def __init__(self, max_steps: int = 3):
        """初始化循环上限。

        Args:
            max_steps: 包含最终答复轮在内的最大模型决策次数。

        Raises:
            ValueError: 步数上限不是正整数时抛出。
        """
        if not isinstance(max_steps, int) or isinstance(max_steps, bool) or max_steps <= 0:
            raise ValueError("max_steps must be a positive integer")
        self.max_steps = max_steps

    def run(
        self,
        client: ModelClient,
        messages: Sequence[Mapping[str, str]],
        registry: ToolRegistry,
    ) -> AgentRunResult:
        """执行模型—工具循环，直到 final 或达到步数上限。

        Args:
            client: 返回模型文本的客户端。
            messages: 本轮开始时的 Context 和会话历史。
            registry: 提供白名单工具的注册表。

        Returns:
            包含最终结构化答复、工具轨迹和实际模型步数的结果。

        Raises:
            ToolLoopError: 最后一个决策步仍提出工具请求时抛出。
            ToolProtocolError: 模型动作协议无效时抛出。
            ToolExecutionError: 工具名称或参数校验失败时抛出。
        """
        current_messages = [dict(message) for message in messages]
        executions: List[ToolExecution] = []
        settings = getattr(client, "settings", None)
        secret = getattr(settings, "api_key", "")
        if not isinstance(secret, str):
            secret = ""

        for step in range(1, self.max_steps + 1):
            print_context(step, current_messages, secret)
            print_process(
                f"第 {step} 次 LLM 请求开始，当前上下文消息数={len(current_messages)}",
                secret,
            )
            raw_action = client.complete(current_messages)
            action = parse_model_action(raw_action)
            if isinstance(action, SupportResponse):
                print_process(
                    f"LLM 响应解析为 final：category={action.category}，"
                    f"summary={action.summary}，sources={action.sources}",
                    secret,
                )
                return AgentRunResult(action, executions, step)
            if not isinstance(action, ToolCallRequest):
                raise ToolProtocolError("model returned an unsupported action")
            if step == self.max_steps:
                raise ToolLoopError(
                    f"maximum model steps reached ({self.max_steps}) before final response"
                )

            print_process(
                f"LLM 响应解析为工具请求：name={action.name}，arguments={action.arguments}",
                secret,
            )
            result = registry.execute(action.name, action.arguments)
            executions.append(ToolExecution(name=action.name, result=result))
            tool_message = (
                f"Tool result for {action.name}: "
                f"{json.dumps(result, ensure_ascii=False, sort_keys=True)}"
            )
            current_messages.extend(
                [
                    {"role": "assistant", "content": raw_action},
                    {"role": "user", "content": tool_message},
                ]
            )
            print_process(f"已将工具观察加入下一次 LLM 上下文：{tool_message}", secret)
        raise ToolLoopError("agent loop ended without a final response")