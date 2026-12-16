from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, List, Mapping, Optional, Sequence

if TYPE_CHECKING:
    from app.planning import PlanProposal


class ContextBudgetError(ValueError):
    """表示保留必要 Agent 状态后仍超过上下文预算。"""


@dataclass(frozen=True)
class AgentContextResult:
    """保存准备好的消息及压缩前后的字符统计。"""

    messages: List[Dict[str, str]]
    compressed: bool
    characters_before: int
    characters_after: int


class AgentContextManager:
    """按字符预算压缩旧轨迹并保留可继续任务所需的状态。"""

    def __init__(self, max_chars: int = 8192):
        """初始化上下文字符预算。

        Args:
            max_chars: 所有消息内容的最大字符数。

        Raises:
            ValueError: 预算不是正整数时抛出。
        """
        self.set_max_chars(max_chars)

    def set_max_chars(self, max_chars: int) -> None:
        """更新上下文字符预算。

        Args:
            max_chars: 所有消息内容的最大字符数。

        Raises:
            ValueError: 预算不是正整数时抛出，原预算保持不变。
        """
        if not isinstance(max_chars, int) or isinstance(max_chars, bool) or max_chars <= 0:
            raise ValueError("max_chars must be a positive integer")
        self.max_chars = max_chars

    def prepare(
        self,
        messages: Sequence[Mapping[str, str]],
        task_context: Sequence[Mapping[str, str]],
        goal: str,
        current_plan: Optional[PlanProposal],
        observations: Sequence[Mapping[str, object]],
    ) -> AgentContextResult:
        """在预算内保留完整历史或生成结构化压缩上下文。

        Args:
            messages: 本次模型请求原本要发送的完整消息。
            task_context: 当前任务开始时的上下文和会话历史。
            goal: 当前任务目标。
            current_plan: 最新计划；尚无计划时为 None。
            observations: 当前任务全部已验证工具观察。

        Returns:
            消息列表及是否压缩、前后字符数。

        Raises:
            ContextBudgetError: 完整消息或必要压缩状态无法放入预算时抛出。
        """
        copied_messages = [dict(message) for message in messages]
        characters_before = self._character_count(copied_messages)
        if characters_before <= self.max_chars:
            return AgentContextResult(
                copied_messages, False, characters_before, characters_before
            )

        if not task_context or not isinstance(goal, str) or not goal.strip():
            raise ContextBudgetError("task context and goal are required for compaction")
        system_message = next(
            (dict(message) for message in task_context if message.get("role") == "system"),
            None,
        )
        if system_message is None:
            raise ContextBudgetError("system instructions are required for compaction")

        plan_payload = None
        if current_plan is not None:
            plan_payload = {
                "goal": current_plan.goal,
                "steps": [
                    {
                        "description": step.description,
                        "tool": step.tool,
                        "arguments": step.arguments,
                    }
                    for step in current_plan.steps
                ],
            }
        state = {
            "goal": goal,
            "current_plan": plan_payload,
            "verified_observations": [dict(item) for item in observations],
        }
        latest_user_message = next(
            (
                message["content"]
                for message in reversed(task_context)
                if message.get("role") == "user"
            ),
            "",
        )
        original_context = [{"role": "user", "content": latest_user_message}]
        compacted_content = (
            "Task context:\n"
            + json.dumps(original_context, ensure_ascii=False, sort_keys=True)
            + "\nCompressed execution state:\n"
            + json.dumps(state, ensure_ascii=False, sort_keys=True)
        )
        compacted_messages = [
            system_message,
            {"role": "user", "content": compacted_content},
        ]
        characters_after = self._character_count(compacted_messages)
        if characters_after > self.max_chars:
            raise ContextBudgetError(
                "required task context and verified state exceed the context budget "
                f"({characters_after} > {self.max_chars} characters)"
            )
        return AgentContextResult(
            compacted_messages, True, characters_before, characters_after
        )

    @staticmethod
    def _character_count(messages: Sequence[Mapping[str, str]]) -> int:
        """计算消息正文的总字符数。

        Args:
            messages: 待测量的模型消息。

        Returns:
            所有消息正文字符数之和。
        """
        return sum(len(message.get("content", "")) for message in messages)