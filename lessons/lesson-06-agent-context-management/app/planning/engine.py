import json
from dataclasses import dataclass
from typing import List, Mapping, Sequence

from app.context import AgentContextManager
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
    context_compressions: int
    characters_before: int
    characters_after: int


class PlanningAgent:
    """逐步执行计划，并根据工具观察请求模型修订计划。"""

    def __init__(self, max_steps: int = 6, context_budget: int = 8192):
        """初始化 Agent 的模型决策次数上限。

        Args:
            max_steps: 包含计划和最终答复在内的最大模型决策次数。
            context_budget: 每次模型请求允许的消息正文字符总数。

        Raises:
            ValueError: 上限不是正整数时抛出。
        """
        if not isinstance(max_steps, int) or isinstance(max_steps, bool) or max_steps <= 0:
            raise ValueError("max_steps must be a positive integer")
        self.max_steps = max_steps
        self.context_manager = AgentContextManager(max_chars=context_budget)

    @property
    def context_budget(self) -> int:
        """返回当前 Agent 上下文字符预算。"""
        return self.context_manager.max_chars

    def set_context_budget(self, context_budget: int) -> None:
        """立即更新后续模型请求使用的上下文字符预算。

        Args:
            context_budget: 所有消息内容的最大字符数。

        Raises:
            ValueError: 预算不是正整数时抛出，原预算保持不变。
        """
        self.context_manager.set_max_chars(context_budget)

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
            )
            if context_result.compressed:
                context_compressions += 1
                log_process(
                    f"第 {model_step} 次上下文压缩触发：待发消息 "
                    f"{context_result.characters_before} 字符 > "
                    f"预算 {self.context_budget} 字符。"
                )
                log_process(
                    "压缩方法：保留 system 指令、当前任务输入、目标、最新计划及 "
                    f"全部 {len(observations)} 条已验证工具观察；用结构化状态替代 "
                    "旧 assistant/tool 轨迹，不调用 LLM 生成摘要。"
                )
                log_process(
                    f"压缩结果：{context_result.characters_before} -> "
                    f"{context_result.characters_after} 字符。"
                )
            else:
                log_process(
                    f"第 {model_step} 次上下文预算检查："
                    f"{context_result.characters_before}/{self.context_budget} 字符，"
                    "未超限，保留完整消息轨迹。"
                )
            characters_before = context_result.characters_before
            characters_after = context_result.characters_after
            current_messages = context_result.messages
            print_context(model_step, current_messages, secret)
            log_process(
                f"第 {model_step} 次 LLM 上下文已准备：压缩={context_result.compressed}，"
                f"字符数 {characters_before}->{characters_after}，目标={goal}，"
                f"计划={latest_plan}，工具观察={observations}"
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
                return PlanningRunResult(
                    action,
                    plans,
                    executions,
                    model_step,
                    context_compressions,
                    characters_before,
                    characters_after,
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
            log_process(
                f"调用工具 {next_step.tool}，入参={next_step.arguments}"
            )
            result = registry.execute(next_step.tool, next_step.arguments)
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