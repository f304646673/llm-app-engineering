from dataclasses import dataclass


@dataclass(frozen=True)
class AgentFeedback:
    """保存一次需要 Agent 处理的执行或验收反馈。"""

    kind: str
    message: str
    attempt: int

    def as_payload(self):
        """返回可注入执行上下文的结构化反馈。

        Returns:
            包含反馈类型、说明和修正序号的字典。
        """
        return {"kind": self.kind, "message": self.message, "attempt": self.attempt}


class CorrectionLimitError(RuntimeError):
    """表示 Agent 已耗尽允许的反馈修正次数。"""
