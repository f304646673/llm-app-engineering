import unittest

from app.memory import ShortTermMemoryStore


class ShortTermMemoryStoreTests(unittest.TestCase):
    """验证短期历史的 Session 隔离和轮次窗口。"""

    def test_keeps_only_recent_complete_turns(self):
        """验证读取历史只返回最近的完整轮次。"""
        memory = ShortTermMemoryStore(max_turns=1)
        memory.append_turn("session-a", "first", "answer one")
        memory.append_turn("session-a", "second", "answer two")

        self.assertEqual(
            memory.get_history("session-a"),
            [
                {"role": "user", "content": "second"},
                {"role": "assistant", "content": "answer two"},
            ],
        )

    def test_isolates_and_clears_session_history(self):
        """验证不同 Session 历史隔离且清除操作只影响目标会话。"""
        memory = ShortTermMemoryStore()
        memory.append_turn("session-a", "private", "answer")

        self.assertEqual(memory.get_history("session-b"), [])
        memory.clear("session-a")
        self.assertEqual(memory.get_history("session-a"), [])

    def test_rejects_invalid_window_and_incomplete_turn(self):
        """验证历史窗口和轮次消息必须有效。"""
        with self.assertRaisesRegex(ValueError, "max_turns"):
            ShortTermMemoryStore(max_turns=0)
        memory = ShortTermMemoryStore()
        with self.assertRaisesRegex(ValueError, "messages"):
            memory.append_turn("session-a", "question", " ")
        self.assertEqual(memory.get_history("session-a"), [])
        with self.assertRaisesRegex(ValueError, "session_id"):
            memory.get_history(" ")


if __name__ == "__main__":
    unittest.main()