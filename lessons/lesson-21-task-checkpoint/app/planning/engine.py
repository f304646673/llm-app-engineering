import json
from dataclasses import dataclass
from typing import List, Mapping, Optional, Sequence

from app.checkpoint import CheckpointError, CheckpointPaused, CheckpointStore, TaskCheckpoint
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
        checkpoint_store: Optional[CheckpointStore] = None,
        task_id: Optional[str] = None,
        pause_after_tools: Optional[int] = None,
    ) -> PlanningRunResult:
        """获取计划、执行首个动作并将观察交回模型，直到任务完成。

        Args:
            client: 返回模型文本的客户端。
            messages: 当前任务的 system、历史和 user 消息。
            registry: 提供白名单工具的注册表。
            checkpoint_store: 可选的单任务 checkpoint 存储。
            task_id: 需要新建或恢复的稳定任务 ID。
            pause_after_tools: 成功执行该数量工具后提交 checkpoint 并暂停。

        Returns:
            包含最终答复、每次计划和工具执行结果的运行记录。

        Raises:
            PlanningLoopError: 决策上限耗尽且模型仍在规划时抛出。
            PlanningProtocolError: 模型计划结构无效时抛出。
            ToolExecutionError: 计划请求的工具无效或参数非法时抛出。
            CheckpointError: checkpoint 不可恢复或无法保存时抛出。
            CheckpointPaused: 达到请求的暂停边界时抛出。
            ValueError: checkpoint 参数组合或暂停数量无效时抛出。
        """
        if (checkpoint_store is None) != (task_id is None):
            raise ValueError("checkpoint_store and task_id must be provided together")
        if pause_after_tools is not None and (
            not isinstance(pause_after_tools, int)
            or isinstance(pause_after_tools, bool)
            or pause_after_tools < 1
        ):
            raise ValueError("pause_after_tools must be a positive integer")

        checkpoint = None
        if checkpoint_store is not None:
            if checkpoint_store.has(task_id):
                checkpoint = checkpoint_store.load(task_id)
                if checkpoint.status != "running":
                    raise CheckpointError("completed checkpoint cannot be resumed")
                if checkpoint.original_messages != [dict(message) for message in messages]:
                    raise CheckpointError("checkpoint messages do not match the requested task")
                print_process(f"已恢复 checkpoint task_id={task_id}")
            else:
                checkpoint = checkpoint_store.start(task_id, messages)

        task_context = (
            [dict(message) for message in checkpoint.original_messages]
            if checkpoint is not None
            else [dict(message) for message in messages]
        )
        current_messages = (
            [dict(message) for message in checkpoint.messages]
            if checkpoint is not None
            else [dict(message) for message in messages]
        )
        plans = [self._restore_plan(plan) for plan in checkpoint.plans] if checkpoint else []
        executions = (
            [ToolExecution(item["name"], item["result"]) for item in checkpoint.tool_executions]
            if checkpoint
            else []
        )
        observations = [dict(item) for item in checkpoint.observations] if checkpoint else []
        completed_model_steps = checkpoint.model_steps if checkpoint else 0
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

        for model_step in range(completed_model_steps + 1, self.max_steps + 1):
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
                run_result = PlanningRunResult(
                    action,
                    plans,
                    executions,
                    model_step,
                    context_compressions,
                    characters_before,
                    characters_after,
                )
                if checkpoint_store is not None and checkpoint is not None:
                    checkpoint_store.save(
                        self._checkpoint_snapshot(
                            checkpoint.task_id,
                            task_context,
                            current_messages,
                            plans,
                            executions,
                            observations,
                            model_step,
                            status="completed",
                            response={
                                "category": action.category,
                                "summary": action.summary,
                                "sources": action.sources,
                            },
                        )
                    )
                    log_process(f"任务已完成并提交 checkpoint task_id={checkpoint.task_id}")
                return run_result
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
            if checkpoint_store is not None and checkpoint is not None:
                checkpoint = self._checkpoint_snapshot(
                    checkpoint.task_id,
                    task_context,
                    current_messages,
                    plans,
                    executions,
                    observations,
                    model_step,
                )
                checkpoint_store.save(checkpoint)
                log_process(
                    f"已提交 checkpoint task_id={checkpoint.task_id}，"
                    f"已完成工具数={len(executions)}"
                )
                if pause_after_tools is not None and len(executions) >= pause_after_tools:
                    raise CheckpointPaused(
                        f"task {checkpoint.task_id} paused after {len(executions)} tool(s)"
                    )
        raise PlanningLoopError("planning agent ended without a final response")

    @staticmethod
    def _plan_payload(plan: PlanProposal) -> dict:
        """将计划转换为 JSON checkpoint 数据。

        Args:
            plan: 当前已解析的计划提议。

        Returns:
            仅包含目标和结构化步骤的 JSON 对象。
        """
        return {
            "goal": plan.goal,
            "steps": [
                {
                    "description": step.description,
                    "tool": step.tool,
                    "arguments": step.arguments,
                }
                for step in plan.steps
            ],
        }

    @staticmethod
    def _restore_plan(payload: dict) -> PlanProposal:
        """从 checkpoint 字典还原计划协议对象。

        Args:
            payload: 已由 checkpoint JSON 读取的计划字典。

        Returns:
            与父课规划协议一致的计划对象。

        Raises:
            CheckpointError: 保存的计划无法解析时抛出。
        """
        try:
            action = parse_planning_action(
                json.dumps(dict(payload, type="plan"), ensure_ascii=False)
            )
        except (TypeError, ValueError) as error:
            raise CheckpointError("checkpoint contains an invalid plan") from error
        if not isinstance(action, PlanProposal):
            raise CheckpointError("checkpoint plan has an invalid action type")
        return action

    @classmethod
    def _checkpoint_snapshot(
        cls,
        task_id: str,
        original_messages: Sequence[Mapping[str, str]],
        messages: Sequence[Mapping[str, str]],
        plans: Sequence[PlanProposal],
        executions: Sequence[ToolExecution],
        observations: Sequence[dict],
        model_steps: int,
        status: str = "running",
        response: Optional[dict] = None,
    ) -> TaskCheckpoint:
        """构造完整 checkpoint 快照，隔离后续 Agent 内存变化。

        Args:
            task_id: 当前任务 ID。
            original_messages: 任务启动时的消息。
            messages: 当前模型上下文。
            plans: 已收到的计划历史。
            executions: 已成功执行的工具轨迹。
            observations: 已进入上下文的工具观察。
            model_steps: 已使用的模型决策次数。
            status: running 或 completed。
            response: completed 状态下的最终答复。

        Returns:
            可直接交给 CheckpointStore 写入的不可变快照。
        """
        return TaskCheckpoint(
            task_id=task_id,
            original_messages=[dict(message) for message in original_messages],
            messages=[dict(message) for message in messages],
            plans=[cls._plan_payload(plan) for plan in plans],
            tool_executions=[
                {"name": execution.name, "result": dict(execution.result)}
                for execution in executions
            ],
            observations=[dict(observation) for observation in observations],
            model_steps=model_steps,
            status=status,
            response=response,
        )