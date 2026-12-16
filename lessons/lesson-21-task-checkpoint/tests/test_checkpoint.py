import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.checkpoint import CheckpointError, CheckpointPaused, CheckpointStore
from app.planning import PlanningAgent
from app.tools import ToolRegistry


def plan_action():
    """构造暂停恢复测试所需的一步订单查询计划。"""
    return json.dumps(
        {
            "type": "plan",
            "goal": "Find shipping status for ORD-1001",
            "steps": [
                {
                    "description": "Look up the order",
                    "tool": "lookup_order",
                    "arguments": {"order_id": "ORD-1001"},
                }
            ],
        }
    )


def final_action():
    """构造引用已执行工具的最终响应。"""
    return json.dumps(
        {
            "type": "final",
            "category": "shipping",
            "summary": "The parcel is in transit.",
            "sources": ["lookup_order"],
        }
    )


class FakeClient:
    """按顺序返回预设动作并记录每次真实请求上下文。"""

    def __init__(self, responses):
        """初始化响应队列。

        Args:
            responses: 按模型调用顺序返回的 JSON 字符串列表。
        """
        self.responses = list(responses)
        self.requests = []

    def complete(self, messages):
        """记录上下文并返回下一个预设模型动作。

        Args:
            messages: 本次实际发送给模型的消息列表。

        Returns:
            响应队列首项。
        """
        self.requests.append([dict(message) for message in messages])
        return self.responses.pop(0)


class CountingRegistry(ToolRegistry):
    """记录订单工具真实执行次数。"""

    def __init__(self):
        """初始化父类工具和调用计数。"""
        super().__init__()
        self.execution_count = 0

    def execute(self, name, arguments):
        """执行父类工具并增加成功调用计数。

        Args:
            name: 工具名。
            arguments: 工具参数对象。

        Returns:
            父类工具返回的结构化观察。
        """
        result = super().execute(name, arguments)
        self.execution_count += 1
        return result


class CheckpointStoreTests(unittest.TestCase):
    """验证 checkpoint 的持久化、格式拒绝和 completed 状态。"""

    def setUp(self):
        """为每项存储测试创建独立临时目录。"""
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary_directory.name)
        self.store = CheckpointStore(self.directory)
        self.messages = [
            {"role": "system", "content": "Use registered tools."},
            {"role": "user", "content": "Find shipping status for ORD-1001"},
        ]

    def tearDown(self):
        """清理当前测试使用的临时目录。"""
        self.temporary_directory.cleanup()

    def test_rejects_malformed_file_and_mismatched_task_id(self):
        """验证损坏 JSON 和路径内 task ID 不匹配都明确失败。"""
        self.store.start("task-1", self.messages)
        path = self.directory / "task-1.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["task_id"] = "task-2"
        path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaisesRegex(CheckpointError, "does not match"):
            self.store.load("task-1")

        path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(CheckpointError):
            self.store.load("task-1")

    def test_failed_atomic_replace_does_not_leave_partial_file(self):
        """验证原子替换失败后不留下半份 checkpoint 或临时文件。"""
        with patch("app.checkpoint.store.os.replace", side_effect=OSError("disk error")):
            with self.assertRaises(CheckpointError):
                self.store.start("task-1", self.messages)

        self.assertEqual(list(self.directory.iterdir()), [])

    def test_rejects_invalid_task_ids(self):
        """验证路径分隔符和空 ID 在文件访问前被拒绝。"""
        for task_id in ("", "../task", "a/b"):
            with self.subTest(task_id=task_id):
                with self.assertRaises(ValueError):
                    self.store.load(task_id)


class CheckpointedPlanningTests(unittest.TestCase):
    """验证工具成功后暂停、重启恢复且不重复执行工具。"""

    def setUp(self):
        """创建隔离 checkpoint 目录和同一任务初始上下文。"""
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.store = CheckpointStore(Path(self.temporary_directory.name))
        self.messages = [
            {"role": "system", "content": "Use registered tools and cite sources."},
            {"role": "user", "content": "Find shipping status for ORD-1001"},
        ]

    def tearDown(self):
        """清理当前测试使用的临时目录。"""
        self.temporary_directory.cleanup()

    def test_resume_uses_saved_observation_without_repeating_tool(self):
        """验证恢复后的请求包含观察，且已完成工具只执行一次。"""
        registry = CountingRegistry()
        first_client = FakeClient([plan_action()])
        agent = PlanningAgent(max_steps=4)

        with self.assertRaises(CheckpointPaused):
            agent.run(
                first_client,
                self.messages,
                registry,
                checkpoint_store=self.store,
                task_id="delivery-1001",
                pause_after_tools=1,
            )

        paused = self.store.load("delivery-1001")
        self.assertEqual(paused.status, "running")
        self.assertEqual(len(paused.tool_executions), 1)
        self.assertEqual(registry.execution_count, 1)
        self.assertIn("Tool result for lookup_order", paused.messages[-1]["content"])

        resumed_client = FakeClient([final_action()])
        result = PlanningAgent(max_steps=4).run(
            resumed_client,
            paused.original_messages,
            registry,
            checkpoint_store=self.store,
            task_id="delivery-1001",
        )

        self.assertEqual(registry.execution_count, 1)
        self.assertEqual(resumed_client.requests[0][-1]["content"], paused.messages[-1]["content"])
        self.assertEqual(len(result.tool_executions), 1)
        self.assertEqual(result.response.summary, "The parcel is in transit.")
        self.assertEqual(self.store.load("delivery-1001").status, "completed")

    def test_completed_checkpoint_cannot_be_resumed(self):
        """验证终态 checkpoint 不会重新进入模型规划循环。"""
        registry = CountingRegistry()
        with self.assertRaises(CheckpointPaused):
            PlanningAgent(max_steps=4).run(
                FakeClient([plan_action()]),
                self.messages,
                registry,
                checkpoint_store=self.store,
                task_id="delivery-1001",
                pause_after_tools=1,
            )
        PlanningAgent(max_steps=4).run(
            FakeClient([final_action()]),
            self.messages,
            registry,
            checkpoint_store=self.store,
            task_id="delivery-1001",
        )

        final_client = FakeClient([final_action()])
        with self.assertRaisesRegex(CheckpointError, "completed checkpoint"):
            PlanningAgent(max_steps=4).run(
                final_client,
                self.messages,
                registry,
                checkpoint_store=self.store,
                task_id="delivery-1001",
            )
        self.assertEqual(final_client.requests, [])


if __name__ == "__main__":
    unittest.main()
