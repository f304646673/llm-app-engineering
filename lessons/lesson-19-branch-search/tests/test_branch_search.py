import unittest
from contextlib import redirect_stdout
from io import StringIO

from app.planning.branch_search import BranchSearchAgent, RouteEnvironment
from main import main


class FixedRanker:
    """按固定顺序返回当前环境的合法路线 ID。"""

    def __init__(self, preferred=None):
        """保存测试所需的首选动作。

        Args:
            preferred: 可选首选路线 ID；其余路线保持候选原顺序。
        """
        self.preferred = preferred

    def rank(self, goal, state, candidates):
        """返回候选路线的完整顺序。

        Args:
            goal: 当前目标。
            state: 当前状态。
            candidates: 环境提供的合法动作。

        Returns:
            候选动作 ID 的完整排列。
        """
        identifiers = [str(step.arguments["route"]) for step in candidates]
        return sorted(
            identifiers,
            key=lambda identifier: (identifier != self.preferred, identifiers.index(identifier)),
        )


class BranchSearchTests(unittest.TestCase):
    """验证有界备选路线探索、状态回退和成功条件。"""

    def test_backtracks_from_failed_branch_and_reaches_goal(self):
        """验证失败快捷路线后恢复 depot 并执行区域路线。"""
        result = BranchSearchAgent().search(
            RouteEnvironment(), "depot", "customer", 3, FixedRanker()
        )

        self.assertTrue(result.success)
        self.assertEqual([step.arguments["route"] for step in result.path], ["regional", "last_mile"])
        self.assertEqual(result.events[0].destination, "closed_road")
        self.assertEqual(result.events[1].kind, "backtrack")
        self.assertEqual(result.events[1].destination, "depot")
        self.assertEqual(result.remaining_budget, 0)
        self.assertEqual(result.final_state, "customer")

    def test_budget_exhaustion_does_not_claim_success(self):
        """验证预算不足时明确失败且保留已尝试分支。"""
        result = BranchSearchAgent().search(
            RouteEnvironment(), "depot", "customer", 1, FixedRanker()
        )

        self.assertFalse(result.success)
        self.assertEqual(result.remaining_budget, 0)
        self.assertEqual(result.events[0].action, "express")

    def test_rejects_invalid_budget(self):
        """验证零、负数、布尔值及小数预算都会被拒绝。"""
        for budget in (0, -1, True, 1.5):
            with self.subTest(budget=budget):
                with self.assertRaises(ValueError):
                    BranchSearchAgent().search(
                        RouteEnvironment(), "depot", "customer", budget, FixedRanker()
                    )

    def test_cli_combines_plan_candidates_and_verified_route(self):
        """验证 CLI 展示父课计划候选、失败回退和契约验收路线。"""
        output = StringIO()
        with redirect_stdout(output):
            result = main(["--demo"])

        self.assertEqual(result, 0)
        self.assertIn("Task:", output.getvalue())
        self.assertIn("分支失败，恢复状态 closed_road -> depot", output.getvalue())
        self.assertIn("Accepted route: regional -> last_mile", output.getvalue())
        self.assertIn("Goal verified by local environment: yes", output.getvalue())


if __name__ == "__main__":
    unittest.main()