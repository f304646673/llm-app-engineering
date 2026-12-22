import json
import unittest
from unittest.mock import Mock

from app.context import ContextBuilder
from app.planning import (
    BranchRankingError,
    BranchSearchAgent,
    ModelBranchRanker,
    RouteEnvironment,
    parse_branch_order,
)


class BranchRankingTests(unittest.TestCase):
    """验证模型排序如何改变分支搜索以及协议校验。"""

    def test_model_order_changes_the_first_searched_branch(self):
        """验证 mock LLM 将 regional 提前后，搜索直接找到该路线。"""
        client = Mock()
        client.complete.return_value = json.dumps(
            {"type": "branch_order", "actions": ["regional", "express"]}
        )
        ranker = ModelBranchRanker(
            client,
            ContextBuilder(
                "Order only the supplied legal route IDs.",
                "The application executes routes and checks the goal.",
            ),
        )

        result = BranchSearchAgent().search(
            RouteEnvironment(), "depot", "customer", 3, ranker
        )

        self.assertTrue(result.success)
        self.assertEqual(result.events[0].action, "regional")
        self.assertEqual(
            [step.arguments["route"] for step in result.path],
            ["regional", "last_mile"],
        )
        self.assertEqual(client.complete.call_count, 1)
        request = client.complete.call_args.args[0]
        self.assertIn('"current_state": "depot"', request[1]["content"])
        self.assertIn('"id": "express"', request[1]["content"])
        self.assertIn('"id": "regional"', request[1]["content"])

    def test_rejects_missing_duplicate_and_unknown_route_ids(self):
        """验证模型不能漏掉、重复或编造环境未提供的动作。"""
        candidates = RouteEnvironment().plan("depot", "Reach customer").steps
        invalid_responses = [
            '{"type":"branch_order","actions":["regional"]}',
            '{"type":"branch_order","actions":["regional","regional"]}',
            '{"type":"branch_order","actions":["regional","teleport"]}',
        ]

        for response in invalid_responses:
            with self.subTest(response=response):
                with self.assertRaises(BranchRankingError):
                    parse_branch_order(response, candidates)

    def test_rejects_non_json_and_wrong_protocol_shape(self):
        """验证非 JSON 和字段/类型不符的模型结果不会进入搜索。"""
        candidates = RouteEnvironment().plan("depot", "Reach customer").steps
        invalid_responses = [
            "not json",
            '{"type":"final","actions":["express","regional"]}',
            '{"type":"branch_order","actions":["express","regional"],"done":true}',
        ]

        for response in invalid_responses:
            with self.subTest(response=response):
                with self.assertRaises(BranchRankingError):
                    parse_branch_order(response, candidates)


if __name__ == "__main__":
    unittest.main()