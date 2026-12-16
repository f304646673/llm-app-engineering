import json
from dataclasses import dataclass
from typing import List, Mapping, Sequence

from app.context import AgentContextManager
from app.console import print_context, print_process
from app.feedback import (
    AgentFeedback,
    CorrectionLimitError,
    FinalResponseChecker,
    FinalResponseValidationError,
)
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
    context_compressions: int
    characters_before: int
    characters_after: int
    corrections: List[AgentFeedback]
    correction_attempts: int


class PlanningAgent:
    """逐步执行计划，并根据工具观察请求模型修订计划。"""

    def __init__(
        self,
        max_steps: int = 6,
        context_budget: int = 8192,
        max_corrections: int = 2,
    ):
        """初始化 Agent 的模型决策次数上限。

        Args:
            max_steps: 包含计划和最终答复在内的最大模型决策次数。
            context_budget: 每次模型请求允许的消息正文字符总数。
            max_corrections: 当前任务允许处理的反馈次数。

        Raises:
            ValueError: 上限不是正整数时抛出。
        """
        if not isinstance(max_steps, int) or isinstance(max_steps, bool) or max_steps <= 0:
            raise ValueError("max_steps must be a positive integer")
        self.max_steps = max_steps
        self.context_manager = AgentContextManager(max_chars=context_budget)
        if (
            not isinstance(max_corrections, int)
            or isinstance(max_corrections, bool)
            or max_corrections < 0
        ):
            raise ValueError("max_corrections must be a non-negative integer")
        self.max_corrections = max_corrections
        self.response_checker = FinalResponseChecker()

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
        task_context = [dict(message) for message in messages]
        plans = []
        executions = []
        observations = []
        corrections = []
        correction_attempts = 0
        context_compressions = 0
        characters_before = 0
        characters_after = 0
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
        goal = next(
            (
                message["content"]
                for message in reversed(task_context)
                if message.get("role") == "user"
            ),
            "",
        )

        for model_step in range(1, self.max_steps + 1):
            latest_plan = plans[-1] if plans else None
            context_result = self.context_manager.prepare(
                current_messages,
                task_context,
                latest_plan.goal if latest_plan else goal,
                latest_plan,
                observations,
                [item.as_payload() for item in corrections],
            )
            if context_result.compressed:
                context_compressions += 1
            characters_before = context_result.characters_before
            characters_after = context_result.characters_after
            current_messages = context_result.messages
            print_context(model_step, current_messages, secret)
            log_process(
                f"第 {model_step} 次 LLM 上下文已准备：压缩={context_result.compressed}，"
                f"字符数 {characters_before}->{characters_after}，目标={goal}，"
                f"计划={latest_plan}，工具观察={observations}，反馈={corrections}"
            )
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
                try:
                    self.response_checker.check(
                        action, [execution.name for execution in executions]
                    )
                except FinalResponseValidationError as error:
                    log_process(f"final 校验失败，反馈给下一次 LLM：{error}")
                    correction_attempts = self._add_feedback(
                        corrections,
                        current_messages,
                        raw_action,
                        "final_check",
                        str(error),
                        correction_attempts,
                        secret,
                    )
                    continue
                return PlanningRunResult(
                    action,
                    plans,
                    executions,
                    model_step,
                    context_compressions,
                    characters_before,
                    characters_after,
                    corrections,
                    correction_attempts,
                )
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
            log_process(f"调用工具 {next_step.tool}，入参={next_step.arguments}")
            try:
                result = registry.execute(next_step.tool, next_step.arguments)
            except ToolExecutionError as error:
                log_process(f"工具 {next_step.tool} 执行失败，将错误反馈给下一次 LLM：{error}")
                correction_attempts = self._add_feedback(
                    corrections,
                    current_messages,
                    raw_action,
                    "tool_error",
                    str(error),
                    correction_attempts,
                    secret,
                )
                continue
            executions.append(ToolExecution(name=next_step.tool, result=result))
            observations.append({"tool": next_step.tool, "result": result})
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

    def _add_feedback(
        self,
        corrections: List[AgentFeedback],
        messages: List[dict],
        raw_action: str,
        kind: str,
        message: str,
        correction_attempts: int,
        secret: str,
    ) -> int:
        """将可恢复错误反馈给模型并增加修正计数。

        Args:
            corrections: 当前任务反馈轨迹。
            messages: 后续模型请求使用的消息列表。
            raw_action: 刚收到的模型计划或最终答复。
            kind: 反馈类型。
            message: 反馈说明。
            correction_attempts: 已用修正次数。
            secret: 需要从流程输出中遮盖的凭据。

        Returns:
            更新后的修正次数。

        Raises:
            CorrectionLimitError: 修正次数已达到上限时抛出。
        """
        if correction_attempts >= self.max_corrections:
            raise CorrectionLimitError(
                f"maximum correction attempts reached ({self.max_corrections}): {message}"
            )
        correction_attempts += 1
        feedback = AgentFeedback(kind, message, correction_attempts)
        corrections.append(feedback)
        print_process(
            f"已将修正反馈加入下一次 LLM 上下文：kind={kind}，"
            f"attempt={correction_attempts}，message={message}",
            secret,
        )
        messages.extend(
            [
                {"role": "assistant", "content": raw_action},
                {
                    "role": "user",
                    "content": (
                        f"Execution feedback ({kind}, correction "
                        f"{correction_attempts}): {message}. Revise your plan or response."
                    ),
                },
            ]
        )
        return correction_attempts