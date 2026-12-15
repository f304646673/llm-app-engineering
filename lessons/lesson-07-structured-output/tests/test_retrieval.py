import json
import tempfile
import unittest
from pathlib import Path

from app.retrieval import KeywordRetriever, RetrievalError


class KeywordRetrieverTests(unittest.TestCase):
    """验证关键词检索的排序、数量限制和输入校验。"""

    def test_returns_stable_top_k_matches(self):
        """验证匹配分数优先且同分时按来源稳定排序。"""
        retriever = KeywordRetriever(
            [
                {"source": "z-source", "text": "order tracking status"},
                {"source": "b-source", "text": "order tracking help"},
                {"source": "a-source", "text": "order status"},
            ],
            top_k=2,
        )

        results = retriever.search("order tracking status")

        self.assertEqual([item.source for item in results], ["z-source", "a-source"])
        self.assertEqual([item.score for item in results], [3, 2])

    def test_returns_no_documents_for_unmatched_query(self):
        """验证无关键词命中时返回空列表且不生成来源。"""
        retriever = KeywordRetriever(
            [{"source": "returns", "text": "unused items can be returned"}]
        )

        self.assertEqual(retriever.search("wireless headphones"), [])

    def test_rejects_empty_query_invalid_limit_and_bad_file(self):
        """验证空查询、无效 top_k 和错误知识库文件均被拒绝。"""
        with self.assertRaises(RetrievalError):
            KeywordRetriever([], top_k=0)
        with self.assertRaises(RetrievalError):
            KeywordRetriever([]).search("!!!")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "knowledge.json"
            path.write_text(json.dumps({"not": "a list"}), encoding="utf-8")
            with self.assertRaisesRegex(RetrievalError, "document list"):
                KeywordRetriever.from_json(path)


if __name__ == "__main__":
    unittest.main()