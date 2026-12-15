import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from unittest.mock import Mock, patch

from app.config import Settings
from app.model import ModelAPIError
from app.session import SessionStore
from main import main


class SessionStoreTests(unittest.TestCase):
    """验证 Session 的创建、隔离、查询和关闭行为。"""

    def setUp(self):
        """使用固定 UTC 时间初始化存储器，保证测试确定性。"""
        self.now = datetime(2026, 12, 2, tzinfo=timezone.utc)
        self.store = SessionStore(clock=lambda: self.now)

    def test_creates_and_reads_session(self):
        """验证创建的 Session 可按标识读取且处于活动状态。"""
        session = self.store.create("customer-001")

        self.assertEqual(self.store.get(session.session_id), session)
        self.assertEqual(session.user_id, "customer-001")
        self.assertTrue(session.is_active)
        self.assertIsNone(session.ended_at)

    def test_sessions_for_same_user_are_distinct(self):
        """验证同一用户可以拥有多个互不相同的活动会话。"""
        first = self.store.create("customer-001")
        second = self.store.create("customer-001")

        self.assertNotEqual(first.session_id, second.session_id)
        self.assertEqual(
            {session.session_id for session in self.store.active_for_user("customer-001")},
            {first.session_id, second.session_id},
        )

    def test_closes_session_without_closing_other_sessions(self):
        """验证关闭一个会话不会影响同一用户的其他会话。"""
        first = self.store.create("customer-001")
        second = self.store.create("customer-001")

        self.assertTrue(self.store.close(first.session_id))
        self.assertFalse(self.store.get(first.session_id).is_active)
        self.assertEqual(
            [session.session_id for session in self.store.active_for_user("customer-001")],
            [second.session_id],
        )
        self.assertFalse(self.store.close(first.session_id))

    def test_rejects_empty_user_and_unknown_session(self):
        """验证空用户标识会报错，未知会话查询和关闭可安全处理。"""
        with self.assertRaisesRegex(ValueError, "user_id"):
            self.store.create(" ")
        self.assertIsNone(self.store.get("unknown"))
        self.assertFalse(self.store.close("unknown"))


class SessionConversationTests(unittest.TestCase):
    """验证 Session 生命周期与前课 Context/LLM 流程的集成。"""

    def setUp(self):
        """准备固定设置、内存存储器和可追踪的 Session 创建结果。"""
        self.settings = Settings(
            api_key="test-key",
            base_url="https://example.test/v1",
            model="test-model",
        )
        self.store = SessionStore(
            clock=lambda: datetime(2026, 12, 3, tzinfo=timezone.utc)
        )
        self.created_sessions = []
        original_create = self.store.create

        def record_create(user_id: str):
            """记录集成流程创建的 Session。

            Args:
                user_id: 新 Session 所属的测试用户标识。

            Returns:
                新创建的 Session 对象。
            """
            session = original_create(user_id)
            self.created_sessions.append(session)
            return session

        self.record_create_patch = patch.object(
            self.store, "create", side_effect=record_create
        )
        self.record_create_patch.start()

    def tearDown(self):
        """停止 Session 创建方法的测试替换。"""
        self.record_create_patch.stop()

    def test_main_routes_between_sessions_and_closes_them_independently(self):
        """验证并行 Session 路由、独立关闭及前课 Context/LLM 流程复用。"""
        model_client = Mock()
        answers = [
            json.dumps(
                {"category": "general", "summary": "第一个会话的回答", "sources": []}
            ),
            json.dumps(
                {"category": "general", "summary": "第二个会话的回答", "sources": []}
            ),
        ]
        active_session_snapshots = []

        def capture_active_sessions(messages):
            """记录每次模型调用时活动 Session 的标识并返回固定回答。

            Args:
                messages: 交给模型客户端的上下文消息列表。

            Returns:
                当前调用对应的固定回答。
            """
            active_session_snapshots.append(
                {session.session_id for session in self.store.active_for_user("customer-001")}
            )
            return answers.pop(0)

        model_client.complete.side_effect = capture_active_sessions
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch("main.Settings.from_env", return_value=self.settings),
            patch("main.SessionStore", return_value=self.store),
            patch("main.ModelClient", return_value=model_client),
            patch(
                "app.session.store.uuid4",
                side_effect=[Mock(hex="session-one"), Mock(hex="session-two")],
            ),
            patch(
                "builtins.input",
                side_effect=[
                    "customer-001",
                    "/new",
                    "/list",
                    "/use session-one",
                    "Question for first session",
                    "/close",
                    "/use session-two",
                    "Question for second session",
                    "/quit",
                ],
            ),
            self.assertLogs("main", level="INFO") as captured_logs,
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertIn("session-one\n", stdout.getvalue())
        self.assertIn("session-two (current)", stdout.getvalue())
        self.assertIn("第一个会话的回答", stdout.getvalue())
        self.assertIn("第二个会话的回答", stdout.getvalue())
        self.assertEqual(len(self.created_sessions), 2)
        self.assertEqual(
            active_session_snapshots,
            [{"session-one", "session-two"}, {"session-two"}],
        )

        expected_questions = [
            "Question for first session",
            "Question for second session",
        ]
        for call, expected_question in zip(
            model_client.complete.call_args_list, expected_questions
        ):
            messages = call.args[0]
            self.assertEqual(
                [message["role"] for message in messages], ["system", "user"]
            )
            self.assertIn("more than 100 Chinese characters", messages[0]["content"])
            self.assertIn("Support hours", messages[0]["content"])
            self.assertEqual(messages[1]["content"], expected_question)
            self.assertNotIn("session-one", str(messages))
            self.assertNotIn("session-two", str(messages))

        log_output = "\n".join(captured_logs.output)
        self.assertIn("session_id=session-one", log_output)
        self.assertIn("session_id=session-two", log_output)
        self.assertFalse(self.store.get("session-one").is_active)
        self.assertFalse(self.store.get("session-two").is_active)

    def test_main_keeps_session_after_model_error_and_retries(self):
        """验证模型失败后 Session 仍可重试，并在退出时清理。"""
        model_client = Mock()
        model_client.complete.side_effect = [
            ModelAPIError("mock failure"),
            json.dumps(
                {
                    "category": "general",
                    "summary": "Recovered answer",
                    "sources": [],
                }
            ),
        ]
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch("main.Settings.from_env", return_value=self.settings),
            patch("main.SessionStore", return_value=self.store),
            patch("main.ModelClient", return_value=model_client),
            patch("app.session.store.uuid4", return_value=Mock(hex="session-retry")),
            patch(
                "builtins.input",
                side_effect=["customer-001", "First attempt", "Retry", "/quit"],
            ),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        self.assertIn("Model request failed: mock failure", stderr.getvalue())
        self.assertIn("Summary: Recovered answer", stdout.getvalue())
        self.assertEqual(len(self.created_sessions), 1)
        stored_session = self.store.get(self.created_sessions[0].session_id)
        self.assertFalse(stored_session.is_active)
        self.assertEqual(model_client.complete.call_count, 2)


if __name__ == "__main__":
    unittest.main()