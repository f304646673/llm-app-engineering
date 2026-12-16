import json
from dataclasses import dataclass
from typing import List, Mapping, Sequence

from app.console import print_context, print_process
from app.model import ModelClient
from app.output import SupportResponse
from app.planning.protocol import (
    PlanProposal,
    PlanningProtocolError,
    parse_planning_action,
)
from app.tools import ToolExecution, ToolExecutionError, ToolRegistry


class PlanningLoopError(RuntimeError):
    """表示规划 Agent 达到模型决策次数上限。"""


@dataclass(frozen=True)
class PlanningRunResult:
    """保存最终答复、计划修订、工具轨迹和模型步数。"""

    response: SupportResponse
    plans: List[PlanProposal]
    tool_executions: List[ToolExecution]
    model_steps: int


class PlanningAgent:
    """逐步执行计划，并根据工具观察请求模型修订计划。"""

    def __init__(self, max_steps: int = 6):
        """初始化 Agent 的模型决策次数上限。

        Args:
            max_steps: 包含计划和最终答复在内的最大模型决策次数。

        Raises:
            ValueError: 上限不是正整数时抛出。
        """
        if not isinstance(max_steps, int) or isinstance(max_steps, bool) or max_steps <= 0:
            raise ValueError("max_steps must be a positive integer")
        self.max_steps = max_steps

    def run(
        self,
        client: ModelClient,
        messages: Sequence[Mapping[str, str]],
        registry: ToolRegistry,
    ) -> PlanningRunResult:
        """获取计划、执行首个动作并将观察交回模型，直到任务完成。

        Args:
            client: 返回模型文本的客户端。
            messages: 当前任务的 system、历史和 user 消息。
            registry: 提供白名单工具的注册表。

        Returns:
            包含最终答复、每次计划和工具执行结果的运行记录。

        Raises:
            PlanningLoopError: 决策上限耗尽且模型仍在规划时抛出。
            PlanningProtocolError: 模型计划结构无效时抛出。
            ToolExecutionError: 计划请求的工具无效或参数非法时抛出。
        """
        current_messages = [dict(message) for message in messages]
        plans = []
        executions = []
        secret = getattr(getattr(client, "settings", None), "api_key", "")
        if not isinstance(secret, str):
            secret = ""

        def log_process(message: str) -> None:
            """使用客户端凭据遮盖规则输出流程事件。

            Args:
                message: 当前阶段的流程日志文本。

            Returns:
                None.
            """
            print_process(message, secret)

        for model_step in range(1, self.max_steps + 1):
            print_context(model_step, current_messages, secret)
            log_process(
                f"第 {model_step} 次 LLM 请求开始，当前上下文消息数={len(current_messages)}"
            )
            raw_action = client.complete(current_messages)
            action = parse_planning_action(raw_action)
            if isinstance(action, SupportResponse):
                log_process(
                    f"LLM 响应解析为 final：category={action.category}，"
                    f"summary={action.summary}，sources={action.sources}"
                )
                return PlanningRunResult(action, plans, executions, model_step)
            if model_step == self.max_steps:
                raise PlanningLoopError(
                    f"maximum planning steps reached ({self.max_steps}) before final response"
                )

            plans.append(action)
            next_step = action.steps[0]
            log_process(
                f"LLM 响应解析为计划：goal={action.goal}；"
                f"下一工具={next_step.tool}，arguments={next_step.arguments}"
            )
            log_process(
                f"调用工具 {next_step.tool}，入参={next_step.arguments}"
            )
            result = registry.execute(next_step.tool, next_step.arguments)
            executions.append(ToolExecution(name=next_step.tool, result=result))
            tool_message = (
                f"Tool result for {next_step.tool}: "
                f"{json.dumps(result, ensure_ascii=False, sort_keys=True)}"
            )
            log_process(f"工具 {next_step.tool} 返回：{result}")
            current_messages.extend(
                [
                    {"role": "assistant", "content": raw_action},
                    {"role": "user", "content": tool_message},
                ]
            )
            log_process(
                f"已将模型计划和工具观察加入下一次 LLM 上下文：{tool_message}"
            )
        raise PlanningLoopError("planning agent ended without a final response")