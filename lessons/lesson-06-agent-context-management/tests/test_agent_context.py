import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import Mock

from app.context import AgentContextManager, ContextBudgetError
from app.model import ModelClient
from app.planning import PlanProposal, PlanStep
from app.planning import PlanningAgent
from app.tools import ToolRegistry


class AgentContextManagerTests(unittest.TestCase):
    """验证上下文预算、状态压缩和必要信息保留。"""

    def test_keeps_messages_unchanged_under_budget(self):
        """验证预算充足时完整消息原样传递且不记为压缩。"""
        messages = [
            {"role": "system", "content": "instructions"},
            {"role": "user", "content": "track ORD-1001"},
        ]
        result = AgentContextManager(max_chars=100).prepare(
            messages, messages, "track ORD-1001", None, []
        )

        self.assertFalse(result.compressed)
        self.assertEqual(result.messages, messages)
        self.assertEqual(result.characters_before, result.characters_after)

    def test_compacts_old_history_and_preserves_task_state(self):
        """验证压缩删除旧轨迹但保留目标、最新计划及所有工具观察。"""
        system = {"role": "system", "content": "instructions"}
        task = {"role": "user", "content": "Track ORD-1001"}
        messages = [
            system,
            task,
            {"role": "assistant", "content": "obsolete detail " * 40},
        ]
        plan = PlanProposal(
            "Track ORD-1001",
            [
                PlanStep(
                    "Track the found shipment",
                    "lookup_shipment",
                    {"tracking_number": "TRK-1001"},
                )
            ],
        )
        observations = [
            {
                "tool": "lookup_order",
                "result": {"tracking_number": "TRK-1001", "found": True},
            }
        ]

        result = AgentContextManager(max_chars=500).prepare(
            messages, [system, task], "Track ORD-1001", plan, observations
        )

        compacted = result.messages[-1]["content"]
        self.assertTrue(result.compressed)
        self.assertLess(result.characters_after, result.characters_before)
        self.assertIn("Track ORD-1001", compacted)
        self.assertIn("Track the found shipment", compacted)
        self.assertIn("TRK-1001", compacted)
        self.assertNotIn("obsolete detail", compacted)

    def test_fails_when_required_state_exceeds_budget(self):
        """验证必要任务信息本身超预算时显式失败而非静默丢弃。"""
        messages = [
            {"role": "system", "content": "instructions"},
            {"role": "user", "content": "track " + "important " * 20},
            {"role": "assistant", "content": "old context " * 20},
        ]

        with self.assertRaises(ContextBudgetError):
            AgentContextManager(max_chars=80).prepare(
                messages,
                messages[:2],
                messages[1]["content"],
                None,
                [],
            )

    def test_rejects_non_positive_or_non_integer_budget(self):
        """验证预算必须是正整数且不能使用布尔值。"""
        for value in (0, -1, True, 2.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    AgentContextManager(max_chars=value)

    def test_updates_budget_and_preserves_it_after_invalid_update(self):
        """验证运行时可更新预算，非法更新不会覆盖原值。"""
        manager = AgentContextManager(max_chars=100)

        manager.set_max_chars(50)
        self.assertEqual(manager.max_chars, 50)
        with self.assertRaises(ValueError):
            manager.set_max_chars(0)
        self.assertEqual(manager.max_chars, 50)


class PlanningContextFlowTests(unittest.TestCase):
    """验证上下文管理器确实接入 Agent 的模型请求循环。"""

    def test_planning_agent_updates_runtime_context_budget(self):
        """验证更新后的预算立即约束模型请求且非法值不覆盖原值。"""
        agent = PlanningAgent(context_budget=800)
        client = Mock(spec=ModelClient)

        agent.set_context_budget(20)
        self.assertEqual(agent.context_budget, 20)
        with self.assertRaises(ValueError):
            agent.set_context_budget(-1)
        self.assertEqual(agent.context_budget, 20)
        with self.assertRaises(ContextBudgetError):
            agent.run(
                client,
                [
                    {"role": "system", "content": "instructions"},
                    {"role": "user", "content": "Track ORD-1001"},
                ],
                ToolRegistry(),
            )
        client.complete.assert_not_called()

    def test_planning_agent_compacts_long_history_before_request(self):
        """验证长历史被压缩且最新目标与工具观察仍可见。"""
        client = Mock(spec=ModelClient)
        client.complete.side_effect = [
            json.dumps(
                {
                    "type": "plan",
                    "goal": "Find ORD-1001",
                    "steps": [
                        {
                            "description": "Find order data",
                            "tool": "lookup_order",
                            "arguments": {"order_id": "ORD-1001"},
                        }
                    ],
                }
            ),
            json.dumps(
                {
                    "type": "final",
                    "category": "order",
                    "summary": "Order ORD-1001 has shipped.",
                    "sources": ["lookup_order"],
                }
            ),
        ]
        messages = [
            {"role": "system", "content": "Plan the task."},
            {"role": "user", "content": "Old conversation " * 100},
            {"role": "assistant", "content": "Old answer " * 100},
            {"role": "user", "content": "Find ORD-1001"},
        ]

        output = StringIO()
        with redirect_stdout(output):
            result = PlanningAgent(max_steps=3, context_budget=520).run(
                client, messages, ToolRegistry()
            )

        self.assertGreater(result.context_compressions, 0)
        self.assertLessEqual(result.characters_after, 520)
        log = output.getvalue()
        trigger_position = log.index("第 1 次上下文压缩触发")
        compacted_context_position = log.index("第 1 次 LLM 上下文组装完成")
        request_position = log.index("第 1 次 LLM 请求开始")
        self.assertIn("待发消息 ", log[trigger_position:])
        self.assertIn("> 预算 520 字符", log[trigger_position:])
        self.assertIn("全部 0 条已验证工具观察", log[trigger_position:])
        self.assertIn("不调用 LLM 生成摘要", log[trigger_position:])
        self.assertLess(trigger_position, compacted_context_position)
        self.assertLess(compacted_context_position, request_position)
        first_request = client.complete.call_args_list[0].args[0]
        self.assertIn("Find ORD-1001", str(first_request))
        self.assertNotIn("Old conversation", str(first_request))
        second_request = client.complete.call_args_list[1].args[0]
        self.assertIn("TRK-1001", str(second_request))


if __name__ == "__main__":
    unittest.main()