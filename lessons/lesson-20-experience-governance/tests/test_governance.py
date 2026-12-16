import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from app.memory import ExperienceGovernance, ExperienceStorageError
from main import main


class ExperienceGovernanceTests(unittest.TestCase):
    """验证证据合并、冲突版本治理、退役过滤和旧格式迁移。"""

    def setUp(self):
        """为每项治理测试创建隔离的临时存储。"""
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary_directory.name) / "experiences.json"
        self.store = ExperienceGovernance(self.path, max_inactive=10)
        self.task = "Find shipping status for ORD-1001"

    def tearDown(self):
        """清理当前测试使用的临时目录。"""
        self.temporary_directory.cleanup()

    def test_merges_and_deduplicates_verified_evidence(self):
        """验证相同概念与工具顺序合并来源且不产生重复版本。"""
        self.assertEqual(
            self.store.reconcile_verified(self.task, ["lookup_order"], ["orders"]),
            "created",
        )
        self.assertEqual(
            self.store.reconcile_verified(
                self.task, ["lookup_order"], ["orders", "tracking"]
            ),
            "merged",
        )
        self.assertEqual(
            self.store.reconcile_verified(self.task, ["lookup_order"], ["tracking"]),
            "duplicate",
        )

        records = self.store.list_records()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].evidence_sources, ["orders", "tracking"])
        self.assertEqual(records[0].status, "active")

    def test_conflicting_verified_trace_supersedes_old_and_is_searchable(self):
        """验证新验证工具顺序取代冲突旧版并成为唯一检索命中。"""
        self.store.reconcile_verified(self.task, ["lookup_order"], ["orders"])
        result = self.store.reconcile_verified(
            self.task, ["lookup_shipment"], ["tracking"]
        )

        self.assertEqual(result, "superseded")
        records = self.store.list_records()
        old = next(record for record in records if record.tool_sequence == ["lookup_order"])
        current = next(
            record for record in records if record.tool_sequence == ["lookup_shipment"]
        )
        matches = self.store.find_relevant("Check shipping status for ORD-1002")
        self.assertEqual(old.status, "superseded")
        self.assertEqual(old.superseded_by, current.experience_id)
        self.assertEqual(current.status, "active")
        self.assertEqual([item.tool_sequence for item in matches], [["lookup_shipment"]])

    def test_obsolete_entries_are_filtered_and_old_inactive_records_are_pruned(self):
        """验证 obsolete 立即退出检索且清理按存储顺序限制历史记录。"""
        self.store.reconcile_verified(self.task, ["lookup_order"], ["orders"])
        self.store.reconcile_verified(self.task, ["lookup_shipment"], ["tracking"])
        active_id = next(
            record.experience_id for record in self.store.list_records()
            if record.status == "active"
        )
        self.store.mark_obsolete(active_id)

        self.assertEqual(self.store.find_relevant(self.task), [])
        self.assertEqual(self.store.prune_inactive(keep=1), 1)
        self.assertEqual(len(self.store.list_records()), 1)
        self.assertNotEqual(self.store.list_records()[0].status, "active")

    def test_reads_lesson_15_v1_and_upgrades_on_mutation(self):
        """验证父课 v1 经验可检索，并在后续写入时升级为 v2。"""
        self.path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "experiences": [
                        {
                            "id": "legacy-entry",
                            "trigger_terms": ["shipping", "status"],
                            "tool_sequence": ["lookup_order"],
                            "evidence_sources": ["orders"],
                            "verified": True,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

        self.assertEqual(
            [entry.tool_sequence for entry in self.store.find_relevant(self.task)],
            [["lookup_order"]],
        )
        self.assertEqual(
            self.store.reconcile_verified(self.task, ["lookup_order"], ["tracking"]),
            "merged",
        )
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(payload["version"], 2)
        self.assertEqual(
            payload["experiences"][0]["evidence_sources"], ["orders", "tracking"]
        )

    def test_rejects_malformed_v2_status(self):
        """验证无效 v2 治理状态被拒绝而非静默忽略。"""
        self.path.write_text(
            json.dumps(
                {
                    "version": 2,
                    "experiences": [
                        {
                            "id": "bad",
                            "trigger_terms": ["shipping", "status"],
                            "tool_sequence": ["lookup_order"],
                            "evidence_sources": ["orders"],
                            "verified": True,
                            "status": [],
                            "revision": 1,
                            "superseded_by": "",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

        with self.assertRaises(ExperienceStorageError):
            self.store.list_records()

    def test_offline_demo_shows_governance_effects(self):
        """验证 CLI 演示合并来源、替换冲突路线并过滤 obsolete 记录。"""
        output = StringIO()
        with redirect_stdout(output):
            with patch("sys.argv", ["main.py", "--demo-governance"]):
                result = main()

        self.assertEqual(result, 0)
        self.assertIn("Repeated evidence: merged", output.getvalue())
        self.assertIn("Conflicting verified trace: superseded", output.getvalue())
        self.assertIn("Active sequence after conflict: ['lookup_shipment']", output.getvalue())
        self.assertIn("Matches after obsolete: 0", output.getvalue())


if __name__ == "__main__":
    unittest.main()
