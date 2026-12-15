from typing import Dict, List


class ShortTermMemoryStore:
    """按 Session 保存有限轮次的短期对话历史。"""

    def __init__(self, max_turns: int = 5):
        """初始化短期历史存储器。

        Args:
            max_turns: 每次读取时保留的最近对话轮数。

        Raises:
            ValueError: 历史轮数不是正整数时抛出。
        """
        if not isinstance(max_turns, int) or isinstance(max_turns, bool) or max_turns <= 0:
            raise ValueError("max_turns must be a positive integer")
        self.max_turns = max_turns
        self._messages: Dict[str, List[Dict[str, str]]] = {}

    def append_turn(self, session_id: str, user_message: str, assistant_message: str) -> None:
        """成功完成一轮后原子追加用户与助手消息。

        Args:
            session_id: 对话所属的非空 Session 标识。
            user_message: 本轮用户输入。
            assistant_message: 本轮模型回答。

        Raises:
            ValueError: 标识或任一消息为空时抛出。
        """
        session_id = session_id.strip()
        user_message = user_message.strip()
        assistant_message = assistant_message.strip()
        if not session_id:
            raise ValueError("session_id must not be empty")
        if not user_message or not assistant_message:
            raise ValueError("messages must not be empty")

        self._messages.setdefault(session_id, []).extend(
            [
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": assistant_message},
            ]
        )

    def get_history(self, session_id: str) -> List[Dict[str, str]]:
        """返回 Session 最近配置数量的消息副本。

        Args:
            session_id: 要读取的 Session 标识。

        Returns:
            按时间顺序排列的 role/content 消息列表。
        """
        session_id = session_id.strip()
        if not session_id:
            raise ValueError("session_id must not be empty")
        messages = self._messages.get(session_id, [])
        return [dict(message) for message in messages[-self.max_turns * 2 :]]

    def clear(self, session_id: str) -> None:
        """清除指定 Session 的短期历史。

        Args:
            session_id: 要清除历史的 Session 标识。
        """
        self._messages.pop(session_id, None)