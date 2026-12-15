import tempfile
import unittest
from pathlib import Path

from app.memory import LongTermMemoryStore, MemoryStorageError


class LongTermMemoryStoreTests(unittest.TestCase):
    """验证长期事实的持久化、用户隔离和安全失败。"""

    def test_persists_facts_and_isolates_users(self):
        """验证不同存储实例共享文件事实但不会串用户。"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.json"
            first_store = LongTermMemoryStore(path)
            first_store.remember("customer-a", "Prefers Chinese")
            first_store.remember("customer-b", "Prefers concise replies")

            reopened_store = LongTermMemoryStore(path)
            self.assertEqual(
                reopened_store.get_facts("customer-a"), ["Prefers Chinese"]
            )
            self.assertEqual(
                reopened_store.get_facts("customer-b"),
                ["Prefers concise replies"],
            )

    def test_forgets_one_fact_and_rejects_invalid_input(self):
        """验证删除按 1 开始的序号生效并拒绝无效输入。"""
        with tempfile.TemporaryDirectory() as directory:
            store = LongTermMemoryStore(Path(directory) / "memory.json")
            store.remember("customer-a", "One")
            store.remember("customer-a", "Two")

            self.assertEqual(store.forget("customer-a", 1), "One")
            self.assertEqual(store.get_facts("customer-a"), ["Two"])
            with self.assertRaises(IndexError):
                store.forget("customer-a", 2)
            with self.assertRaisesRegex(ValueError, "fact"):
                store.remember("customer-a", " ")

    def test_rejects_corrupt_file_without_overwriting_it(self):
        """验证损坏存储会报错且不会被保存操作覆盖。"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.json"
            path.write_text("{broken", encoding="utf-8")
            store = LongTermMemoryStore(path)

            with self.assertRaises(MemoryStorageError):
                store.get_facts("customer-a")
            with self.assertRaises(MemoryStorageError):
                store.remember("customer-a", "Keep this safe")
            self.assertEqual(path.read_text(encoding="utf-8"), "{broken")


if __name__ == "__main__":
    unittest.main()