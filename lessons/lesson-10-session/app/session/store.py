from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Callable, Dict, Optional
from uuid import uuid4


@dataclass(frozen=True)
class Session:
    """保存单段会话的身份、所属用户和生命周期时间。"""

    session_id: str
    user_id: str
    created_at: datetime
    ended_at: Optional[datetime] = None

    @property
    def is_active(self) -> bool:
        """判断会话是否尚未结束。

        Returns:
            会话未设置结束时间时返回 True，否则返回 False。
        """
        return self.ended_at is None


class SessionStore:
    """在内存中管理 Session 的创建、查询和关闭。"""

    def __init__(self, clock: Optional[Callable[[], datetime]] = None):
        """初始化存储器。

        Args:
            clock: 可选时钟函数，默认使用当前 UTC 时间，便于测试注入固定时钟。
        """
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._sessions: Dict[str, Session] = {}

    def create(self, user_id: str) -> Session:
        """为指定用户创建一个新的活动会话。

        Args:
            user_id: 会话所属用户的非空标识。

        Returns:
            新建的 Session 对象。

        Raises:
            ValueError: 用户标识为空或仅包含空白字符时抛出。
        """
        user_id = user_id.strip()
        if not user_id:
            raise ValueError("user_id must not be empty")

        session = Session(
            session_id=uuid4().hex,
            user_id=user_id,
            created_at=self._clock(),
        )
        self._sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> Optional[Session]:
        """根据标识查询会话。

        Args:
            session_id: 要查询的会话标识。

        Returns:
            找到时返回 Session，否则返回 None。
        """
        return self._sessions.get(session_id)

    def close(self, session_id: str) -> bool:
        """结束指定的活动会话。

        Args:
            session_id: 要关闭的会话标识。

        Returns:
            首次成功关闭时返回 True；会话不存在或已关闭时返回 False。
        """
        session = self._sessions.get(session_id)
        if session is None or not session.is_active:
            return False

        self._sessions[session_id] = replace(session, ended_at=self._clock())
        return True

    def active_for_user(self, user_id: str) -> list[Session]:
        """列出指定用户当前仍活动的会话。

        Args:
            user_id: 要筛选的用户标识。

        Returns:
            该用户所有活动 Session 的列表。
        """
        return [
            session
            for session in self._sessions.values()
            if session.user_id == user_id and session.is_active
        ]