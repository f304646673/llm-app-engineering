import json
import tempfile
import unittest
from pathlib import Path

from app.memory import ExperienceStorageError, ExperienceStore, render_experiences


class ExperienceStoreTests(unittest.TestCase):
    """验证已验证经验的安全保存、检索和上下文呈现。"""

    def setUp(self):
        """为每项存储测试创建独立临时目录。"""
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary_directory.name) / "experiences.json"
        self.store = ExperienceStore(self.path)

    def tearDown(self):
        """清理当前测试使用的临时目录。"""
        self.temporary_directory.cleanup()

    def test_saves_only_general_terms_and_retrieves_similar_task_after_reload(self):
        """验证持久化只保留通用经验，并可命中相似的新任务。"""
        task = (
            "Find shipping status for ORD-1001. Look up the order first, then use "
            "its returned tracking number to check the shipment."
        )
        saved = self.store.save_verified(
            task,
            ["lookup_order", "lookup_shipment"],
            ["lookup_order", "lookup_shipment"],
        )

        reloaded = ExperienceStore(self.path)
        matches = reloaded.find_relevant(
            "Find shipping status for ORD-1002. Look up the order first, then use "
            "its returned tracking number to check the shipment."
        )
        file_text = self.path.read_text(encoding="utf-8")
        context = render_experiences(matches)

        self.assertTrue(saved)
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].tool_sequence, ["lookup_order", "lookup_shipment"])
        self.assertIn("lookup_order -> lookup_shipment", context)
        self.assertIn("evidence: lookup_order, lookup_shipment", context)
        self.assertIn("actual values from prior tool observations", context)
        self.assertNotIn("structured references", context)
        self.assertNotIn("ORD-1001", file_text)
        self.assertNotIn(task, file_text)

    def test_does_not_match_unrelated_or_single_shared_term(self):
        """验证不相关任务或只共享一个词的任务不会误用经验。"""
        self.store.save_verified(
            "Find shipping status for ORD-1001",
            ["lookup_order"],
            ["lookup_order"],
        )

        self.assertEqual(self.store.find_relevant("Explain the refund policy"), [])
        self.assertEqual(self.store.find_relevant("Check order refund policy"), [])
        self.assertEqual(render_experiences([]), "")

    def test_skips_tasks_without_enough_general_terms(self):
        """验证无法形成足够通用触发词的任务不会保存经验。"""
        saved = self.store.save_verified(
            "ORD-1001", ["lookup_order"], ["lookup_order"]
        )

        self.assertFalse(saved)
        self.assertFalse(self.path.exists())

    def test_rejects_corrupt_or_unverified_storage(self):
        """验证损坏 JSON 和未验证条目会明确报错，不被静默清除。"""
        self.path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(ExperienceStorageError):
            self.store.find_relevant("Find shipping status")

        payload = {
            "version": 1,
            "experiences": [
                {
                    "id": "example",
                    "trigger_terms": ["shipping", "status"],
                    "tool_sequence": ["lookup_order"],
                    "evidence_sources": ["lookup_order"],
                    "verified": False,
                }
            ],
        }
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaisesRegex(ExperienceStorageError, "only verified"):
            self.store.find_relevant("Find shipping status")

    def test_rejects_invalid_threshold_and_sequence(self):
        """验证无效检索阈值和空工具轨迹在写入前被拒绝。"""
        with self.assertRaises(ValueError):
            ExperienceStore(self.path, similarity_threshold=0)
        with self.assertRaisesRegex(ValueError, "tool_sequence"):
            self.store.save_verified("Find shipping status", [], ["lookup_order"])


if __name__ == "__main__":
    unittest.main()