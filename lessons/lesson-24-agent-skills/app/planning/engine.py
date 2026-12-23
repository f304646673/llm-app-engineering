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
    PlanStep,
    PlanningProtocolError,
    parse_planning_action,
)
from app.tools import ToolExecution, ToolExecutionError, ToolRegistry


class PlanningLoopError(RuntimeError):
    """表示规划 Agent 达到模型决策次数上限。"""


class PlanBindingError(ValueError):
    """表示计划参数引用了不可用的工具结果字段。"""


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
    """执行有序计划批次，并根据整批工具观察请求模型修订计划。"""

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
        preferred_tool_sequence: Sequence[str] = (),
    ) -> PlanningRunResult:
        """执行完整计划步骤；适用时按已验证经验优先排列步骤。

        Args:
            client: 返回模型文本的客户端。
            messages: 当前任务的 system、历史和 user 消息。
            registry: 提供白名单工具的注册表。
            preferred_tool_sequence: 可选的经验工具顺序；只用于选择模型计划中已提出的步骤。

        Returns:
            包含最终答复、每次计划和工具执行结果的运行记录。

        Raises:
            PlanningLoopError: 决策上限耗尽且模型仍未返回 final 时抛出。
            PlanningProtocolError: 模型计划结构无效时抛出。
            ToolExecutionError: 工具错误会反馈；修正次数耗尽时可能终止运行。
        """
        current_messages = [dict(message) for message in messages]
        task_context = [dict(message) for message in messages]
        plans = []
        executions = []
        observations = []
        corrections = []
        correction_attempts = 0
        experience_index = 0
        experience_active = bool(preferred_tool_sequence)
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
            ordered_steps = list(action.steps)
            if experience_active:
                remaining_steps = list(action.steps)
                preferred_steps = []
                next_experience_index = experience_index
                while next_experience_index < len(preferred_tool_sequence):
                    preferred_tool = preferred_tool_sequence[next_experience_index]
                    matching_index = next(
                        (
                            index
                            for index, step in enumerate(remaining_steps)
                            if step.tool == preferred_tool
                        ),
                        None,
                    )
                    if matching_index is None:
                        break
                    preferred_steps.append(remaining_steps.pop(matching_index))
                    next_experience_index += 1

                if preferred_steps:
                    preferred_order = preferred_steps + remaining_steps
                    if self._preserves_plan_dependencies(
                        preferred_order, observations
                    ):
                        ordered_steps = preferred_order
                        log_process(
                            "经验执行偏好：当前计划匹配的工具步骤将按已验证顺序优先执行；"
                            "参数仍使用本次计划值"
                        )
                    else:
                        experience_active = False
                        log_process(
                            "经验工具顺序与当前计划的数据依赖冲突；"
                            "保持模型计划顺序并停用本次偏好"
                        )
                else:
                    preferred_tool = preferred_tool_sequence[experience_index]
                    log_process(
                        f"经验建议下一工具={preferred_tool} 未出现在当前计划；"
                        "按模型计划顺序继续，本任务不再套用该经验顺序"
                    )
                    experience_active = False

            log_process(
                f"LLM 响应解析为完整计划：goal={action.goal}；"
                f"步骤={[step.tool for step in ordered_steps]}"
            )
            current_messages.append({"role": "assistant", "content": raw_action})
            batch_failed = False
            for step_index, plan_step in enumerate(ordered_steps, start=1):
                try:
                    resolved_arguments = self._resolve_arguments(
                        plan_step.arguments, observations
                    )
                    log_process(
                        f"执行计划步骤 {step_index}/{len(ordered_steps)}："
                        f"{plan_step.tool}，入参={resolved_arguments}"
                    )
                    result = registry.execute(plan_step.tool, resolved_arguments)
                except (PlanBindingError, ToolExecutionError) as error:
                    feedback_kind = (
                        "plan_binding"
                        if isinstance(error, PlanBindingError)
                        else "tool_error"
                    )
                    log_process(
                        f"计划步骤 {plan_step.tool} 执行失败，停止本批剩余步骤并反馈：{error}"
                    )
                    correction_attempts = self._add_feedback(
                        corrections,
                        current_messages,
                        raw_action,
                        feedback_kind,
                        str(error),
                        correction_attempts,
                        secret,
                        include_action=False,
                    )
                    batch_failed = True
                    break

                executions.append(ToolExecution(name=plan_step.tool, result=result))
                observations.append({"tool": plan_step.tool, "result": result})
                if (
                    experience_active
                    and experience_index < len(preferred_tool_sequence)
                    and plan_step.tool == preferred_tool_sequence[experience_index]
                ):
                    experience_index += 1
                    if experience_index >= len(preferred_tool_sequence):
                        experience_active = False
                tool_message = (
                    f"Tool result for {plan_step.tool}: "
                    f"{json.dumps(result, ensure_ascii=False, sort_keys=True)}"
                )
                log_process(f"工具 {plan_step.tool} 返回：{result}")
                current_messages.append({"role": "user", "content": tool_message})
                log_process(f"已将工具观察加入下一次 LLM 上下文：{tool_message}")
            if batch_failed:
                continue
        raise PlanningLoopError("planning agent ended without a final response")

    @staticmethod
    def _preserves_plan_dependencies(
        steps: Sequence[PlanStep],
        observations: Sequence[Mapping[str, object]],
    ) -> bool:
        """检查步骤重排是否仍让每个结构化引用先于其来源工具结果。

        Args:
            steps: 经验偏好重排后的计划步骤。
            observations: 当前任务中已成功执行的工具结果。

        Returns:
            若所有可识别的工具结果引用均有先前来源则返回 True。
        """
        plan_tools = {step.tool for step in steps}
        observed_references = {
            (tool_name, field_name)
            for observation in observations
            if isinstance(observation.get("tool"), str)
            and isinstance(observation.get("result"), Mapping)
            and observation["result"].get("found") is True
            for tool_name in (observation["tool"],)
            for field_name, field_value in observation["result"].items()
            if field_value is not None
        }
        executed_tools = set()
        for step in steps:
            for value in step.arguments.values():
                if not isinstance(value, dict) or "$from_tool" not in value:
                    continue
                if set(value) != {"$from_tool"}:
                    return False
                reference = value["$from_tool"]
                if (
                    not isinstance(reference, dict)
                    or set(reference) != {"tool", "field"}
                    or not isinstance(reference.get("tool"), str)
                    or not isinstance(reference.get("field"), str)
                ):
                    return False
                source_tool = reference["tool"]
                source_field = reference["field"]
                if source_tool in plan_tools:
                    if source_tool not in executed_tools:
                        return False
                elif (source_tool, source_field) not in observed_references:
                    return False
            executed_tools.add(step.tool)
        return True

    @staticmethod
    def _resolve_arguments(
        arguments: Mapping[str, object],
        observations: Sequence[Mapping[str, object]],
    ) -> dict:
        """将参数中的前序工具引用替换为已成功观察到的实际字段值。

        Args:
            arguments: 当前计划步骤的参数字典。
            observations: 当前任务中已成功执行的工具结果。

        Returns:
            已解析工具引用的新参数字典。

        Raises:
            PlanBindingError: 引用结构错误、来源不存在或来源字段不可用时抛出。
        """
        resolved = {}
        for argument_name, value in arguments.items():
            if not isinstance(value, dict) or "$from_tool" not in value:
                resolved[argument_name] = value
                continue
            if set(value) != {"$from_tool"}:
                raise PlanBindingError(
                    "tool result reference must be the only argument value field"
                )
            reference = value["$from_tool"]
            if (
                not isinstance(reference, dict)
                or set(reference) != {"tool", "field"}
                or not isinstance(reference.get("tool"), str)
                or not isinstance(reference.get("field"), str)
            ):
                raise PlanBindingError(
                    "tool result reference must contain string tool and field names"
                )
            source = next(
                (
                    observation
                    for observation in reversed(observations)
                    if observation.get("tool") == reference["tool"]
                ),
                None,
            )
            if source is None:
                raise PlanBindingError(
                    f"referenced tool has no prior result: {reference['tool']}"
                )
            result = source.get("result")
            if not isinstance(result, Mapping) or result.get("found") is not True:
                raise PlanBindingError(
                    f"referenced tool did not return a usable result: {reference['tool']}"
                )
            field_name = reference["field"]
            if field_name not in result or result[field_name] is None:
                raise PlanBindingError(
                    f"referenced result is missing field: {reference['tool']}.{field_name}"
                )
            resolved[argument_name] = result[field_name]
        return resolved

    def _add_feedback(
        self,
        corrections: List[AgentFeedback],
        messages: List[dict],
        raw_action: str,
        kind: str,
        message: str,
        correction_attempts: int,
        secret: str,
        include_action: bool = True,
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
            include_action: 消息中尚未包含当前动作时是否追加。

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
        if include_action:
            messages.append({"role": "assistant", "content": raw_action})
        messages.append(
            {
                "role": "user",
                "content": (
                    f"Execution feedback ({kind}, correction "
                    f"{correction_attempts}): {message}. Revise your plan or response."
                ),
            }
        )
        return correction_attempts