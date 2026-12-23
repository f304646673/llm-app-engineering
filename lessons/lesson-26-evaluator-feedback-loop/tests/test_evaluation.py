import json
import unittest
from unittest.mock import Mock

from app.evaluation import (
    EvaluationProtocolError,
    EvaluationResult,
    Evaluator,
    EvaluatorFeedbackLoop,
)
from app.feedback import FinalResponseValidationError
from app.output import SupportResponse


class EvaluatorFeedbackLoopTests(unittest.TestCase):
    """验证独立评估意见如何驱动有界答复修订。"""

    def setUp(self):
        """创建一份首稿、任务证据和已执行来源。"""
        self.initial = SupportResponse(
            "shipping", "The parcel shipped.", ["lookup_order"]
        )
        self.task = "Find shipping status and estimated delivery for ORD-1001"
        self.evidence = json.dumps(
            {
                "lookup_order": {
                    "status": "shipped",
                    "estimated_delivery": "2026-12-18",
                }
            }
        )

    def test_passed_evaluation_returns_initial_draft_without_revision(self):
        """验证通过的独立评估直接返回首稿且不调用生成器修订。"""
        evaluator_client = Mock()
        evaluator_client.complete.return_value = json.dumps(
            {"passed": True, "findings": []}
        )
        revision_client = Mock()

        result = EvaluatorFeedbackLoop(
            Evaluator(evaluator_client), revision_client
        ).run(self.task, self.initial, self.evidence, ["lookup_order"])

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.response, self.initial)
        self.assertEqual(result.revision_count, 0)
        revision_client.complete.assert_not_called()
        evaluation_input = json.loads(
            evaluator_client.complete.call_args.args[0][1]["content"]
        )
        self.assertEqual(evaluation_input["task"], self.task)
        self.assertEqual(evaluation_input["evidence"], self.evidence)

    def test_finding_is_sent_to_generator_and_revised_draft_is_rechecked(self):
        """验证 evaluator 指出遗漏后生成器收到意见并提交通过的新稿。"""
        evaluator_client = Mock()
        evaluator_client.complete.side_effect = [
            json.dumps(
                {
                    "passed": False,
                    "findings": ["Include the estimated delivery date from evidence."],
                }
            ),
            json.dumps({"passed": True, "findings": []}),
        ]
        revision_client = Mock()
        revision_client.complete.return_value = json.dumps(
            {
                "category": "shipping",
                "summary": "The parcel shipped and is estimated for 2026-12-18.",
                "sources": ["lookup_order"],
            }
        )

        result = EvaluatorFeedbackLoop(
            Evaluator(evaluator_client), revision_client, max_revisions=1
        ).run(self.task, self.initial, self.evidence, ["lookup_order"])

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.revision_count, 1)
        self.assertEqual(len(result.evaluations), 2)
        self.assertIn(
            "Include the estimated delivery date",
            str(revision_client.complete.call_args.args[0]),
        )
        self.assertIn("2026-12-18", result.response.summary)

    def test_failed_evaluations_stop_at_revision_budget(self):
        """验证预算耗尽返回失败状态且不生成额外修订。"""
        failed = json.dumps(
            {"passed": False, "findings": ["Still missing required detail."]}
        )
        evaluator_client = Mock()
        evaluator_client.complete.side_effect = [failed, failed]
        revision_client = Mock()
        revision_client.complete.return_value = json.dumps(
            {
                "category": "shipping",
                "summary": "A revised answer.",
                "sources": ["lookup_order"],
            }
        )

        result = EvaluatorFeedbackLoop(
            Evaluator(evaluator_client), revision_client, max_revisions=1
        ).run(self.task, self.initial, self.evidence, ["lookup_order"])

        self.assertEqual(result.status, "exhausted")
        self.assertIsNone(result.response)
        self.assertEqual(result.revision_count, 1)
        self.assertEqual(evaluator_client.complete.call_count, 2)
        self.assertEqual(revision_client.complete.call_count, 1)
        self.assertEqual(result.evaluations[-1].evaluation.findings, ["Still missing required detail."])

    def test_invalid_evaluation_schema_is_rejected(self):
        """验证 evaluator 不可用无意见的失败状态绕过修订协议。"""
        for payload in (
            {"passed": False, "findings": []},
            {"passed": True, "findings": ["extra"]},
            {"passed": "yes", "findings": []},
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(EvaluationProtocolError):
                    EvaluationResult.parse(json.dumps(payload))

    def test_final_source_check_still_blocks_evaluator_approval(self):
        """验证 evaluator 通过不能覆盖本地实际来源校验失败。"""
        evaluator_client = Mock()
        evaluator_client.complete.return_value = json.dumps(
            {"passed": True, "findings": []}
        )
        wrong_source = SupportResponse("shipping", "In transit.", ["fake_tool"])

        with self.assertRaises(FinalResponseValidationError):
            EvaluatorFeedbackLoop(Evaluator(evaluator_client), Mock()).run(
                self.task, wrong_source, self.evidence, ["lookup_order"]
            )

    def test_revision_limit_must_be_non_negative_integer(self):
        """验证修订次数限制拒绝负数、布尔和非整数值。"""
        for value in (-1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    EvaluatorFeedbackLoop(Evaluator(Mock()), Mock(), value)


if __name__ == "__main__":
    unittest.main()