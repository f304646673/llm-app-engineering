import json
from dataclasses import dataclass
from typing import List, Mapping, Sequence

from app.console import print_context, print_process
from app.model import ModelClient
from app.output import SupportResponse
from app.planning.protocol import (
    PlanProposal,
    PlanStep,
    PlanningProtocolError,
    parse_planning_action,
)
from app.planning.source_checker import FinalResponseValidationError, validate_sources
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
    """每轮执行一个工具，并根据实际观察请求模型重新规划。"""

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
        preferred_tool_sequence: Sequence[str] = (),
    ) -> PlanningRunResult:
        """执行单个工具并把观察交回模型，直到任务完成。

        Args:
            client: 返回模型文本的客户端。
            messages: 当前任务的 system、历史和 user 消息。
            registry: 提供白名单工具的注册表。
            preferred_tool_sequence: 可选经验顺序，只能选择模型当前提出的工具。

        Returns:
            包含最终答复、计划、工具执行结果和模型步数的运行记录。

        Raises:
            PlanningLoopError: 决策上限耗尽且模型仍在规划时抛出。
            PlanningProtocolError: 模型计划结构无效时抛出。
            ToolExecutionError: 计划请求的工具无效或参数非法时抛出。
            FinalResponseValidationError: final 来源与成功执行工具不完全一致时抛出。
        """
        current_messages = [dict(message) for message in messages]
        plans = []
        executions = []
        preference_index = 0
        preference_active = bool(preferred_tool_sequence)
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
                validate_sources(action, [execution.name for execution in executions])
                return PlanningRunResult(action, plans, executions, model_step)

            if model_step == self.max_steps:
                raise PlanningLoopError(
                    f"maximum planning steps reached ({self.max_steps}) before final response"
                )

            plans.append(action)
            active_preference = preferred_tool_sequence if preference_active else ()
            next_step = self._select_step(action, active_preference, preference_index)
            if preference_active:
                expected_tool = preferred_tool_sequence[preference_index]
                if next_step.tool == expected_tool:
                    preference_index += 1
                    preference_active = preference_index < len(preferred_tool_sequence)
                    log_process(f"经验执行偏好：当前计划提出的 {next_step.tool} 被优先选择")
                else:
                    preference_active = False
                    log_process(
                        f"经验建议下一工具={expected_tool} 未出现在当前计划；"
                        "按模型计划首步继续，本任务不再套用该经验顺序"
                    )

            log_process(
                f"LLM 响应解析为计划：goal={action.goal}；"
                f"下一工具={next_step.tool}，arguments={next_step.arguments}"
            )
            log_process(f"调用工具 {next_step.tool}，入参={next_step.arguments}")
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
            log_process(f"已将模型计划和工具观察加入下一次 LLM 上下文：{tool_message}")
        raise PlanningLoopError("planning agent ended without a final response")

    @staticmethod
    def _select_step(
        proposal: PlanProposal,
        preferred_tool_sequence: Sequence[str],
        preference_index: int,
    ) -> PlanStep:
        """从当前模型提议中选择经验建议工具，否则使用模型首步。

        Args:
            proposal: 当前模型返回的完整候选计划。
            preferred_tool_sequence: 已验证经验中的工具顺序。
            preference_index: 本任务尚未消费的经验顺序位置。

        Returns:
            将在本轮执行的单个模型计划步骤。
        """
        if preference_index < len(preferred_tool_sequence):
            preferred_tool = preferred_tool_sequence[preference_index]
            match = next(
                (step for step in proposal.steps if step.tool == preferred_tool),
                None,
            )
            if match is not None:
                return match
        return proposal.steps[0]