from typing import Iterable, Set

from app.output import SupportResponse


class FinalResponseValidationError(ValueError):
    """表示最终答复未能引用实际使用的工具来源。"""


class FinalResponseChecker:
    """确定性检查 final 是否准确引用当前任务使用过的工具。"""

    def check(
        self, response: SupportResponse, executed_tool_names: Iterable[str]
    ) -> None:
        """检查来源与实际成功执行的工具是否完全一致。

        Args:
            response: 已通过结构校验的最终客服答复。
            executed_tool_names: 当前任务成功执行的工具名称。

        Raises:
            FinalResponseValidationError: 缺少实际工具来源或引用未执行工具时抛出。
        """
        expected: Set[str] = set(executed_tool_names)
        actual = set(response.sources)
        missing = sorted(expected - actual)
        unsupported = sorted(actual - expected)
        if missing or unsupported:
            details = []
            if missing:
                details.append(f"missing tool sources: {', '.join(missing)}")
            if unsupported:
                details.append(f"sources were not executed: {', '.join(unsupported)}")
            raise FinalResponseValidationError("; ".join(details))