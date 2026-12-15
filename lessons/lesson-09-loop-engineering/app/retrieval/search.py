import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List


class RetrievalError(ValueError):
    """表示检索查询、参数或知识库格式无效。"""


@dataclass(frozen=True)
class RetrievedDocument:
    """保存检索到的来源标识、正文和关键词匹配分数。"""

    source: str
    text: str
    score: int


class KeywordRetriever:
    """使用词面重叠对小型文档集合进行确定性检索。"""

    def __init__(self, documents: Iterable[dict], top_k: int = 2):
        """校验文档集合并初始化检索数量。

        Args:
            documents: 含有 source 和 text 字段的文档集合。
            top_k: 每次搜索最多返回的文档数量。

        Raises:
            RetrievalError: 文档格式无效或 top_k 不是正整数时抛出。
        """
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
            raise RetrievalError("top_k must be a positive integer")
        self.top_k = top_k
        self._documents = []
        for document in documents:
            if (
                not isinstance(document, dict)
                or not isinstance(document.get("source"), str)
                or not document["source"].strip()
                or not isinstance(document.get("text"), str)
                or not document["text"].strip()
            ):
                raise RetrievalError("each document needs non-empty source and text")
            self._documents.append(
                {
                    "source": document["source"].strip(),
                    "text": document["text"].strip(),
                    "terms": self._tokenize(document["text"]),
                }
            )

    @classmethod
    def from_json(cls, path: Path, top_k: int = 2) -> "KeywordRetriever":
        """从 JSON 文件加载知识库并创建检索器。

        Args:
            path: JSON 文档数组的文件路径。
            top_k: 每次搜索最多返回的文档数量。

        Returns:
            可执行本地关键词搜索的检索器。

        Raises:
            RetrievalError: 文件无法读取、解析或顶层结构无效时抛出。
        """
        try:
            documents = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RetrievalError(f"could not load knowledge base: {path}") from error
        if not isinstance(documents, list):
            raise RetrievalError("knowledge base must be a JSON document list")
        return cls(documents, top_k=top_k)

    def search(self, query: str) -> List[RetrievedDocument]:
        """按查询词命中数量排序并返回有限结果。

        Args:
            query: 非空自然语言查询。

        Returns:
            按分数降序、来源标识升序排列的命中文档。

        Raises:
            RetrievalError: 查询为空或仅包含标点时抛出。
        """
        terms = set(self._tokenize(query))
        if not terms:
            raise RetrievalError("query must contain searchable terms")
        scored = []
        for document in self._documents:
            score = len(terms.intersection(document["terms"]))
            if score:
                scored.append(
                    RetrievedDocument(
                        source=document["source"],
                        text=document["text"],
                        score=score,
                    )
                )
        return sorted(scored, key=lambda item: (-item.score, item.source))[: self.top_k]

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """将文本转换为小写的字母数字关键词。

        Args:
            text: 待拆分的文本。

        Returns:
            文本中的关键词列表。
        """
        terms = re.findall(r"[a-z0-9]+", text.lower())
        normalized = []
        for term in terms:
            if term.endswith("ing") and len(term) > 5:
                term = term[:-3]
            elif term.endswith("ies") and len(term) > 4:
                term = term[:-3] + "y"
            elif term.endswith("s") and not term.endswith(("ss", "us", "is")):
                term = term[:-1]
            normalized.append(term)
        return normalized