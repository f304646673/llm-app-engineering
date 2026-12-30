import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Set


class ExperienceStorageError(RuntimeError):
    """表示经验文件无法读取、解析或写入。"""


@dataclass(frozen=True)
class Experience:
    """保存经过验证的通用任务触发词、工具顺序和证据来源。"""

    experience_id: str
    trigger_terms: List[str]
    tool_sequence: List[str]
    evidence_sources: List[str]


class ExperienceStore:
    """使用本地 JSON 文件保存并按关键词检索成功任务经验。"""

    _STOP_WORDS = {
        "and", "are", "for", "from", "get", "please", "the", "this", "that",
        "with", "you", "your", "find", "check", "look", "show", "what", "when",
        "where", "how", "can", "could", "would", "should", "about", "into",
    }

    def __init__(
        self,
        path: Path,
        similarity_threshold: float = 0.5,
        minimum_shared_terms: int = 2,
    ):
        """初始化经验文件和确定性检索阈值。

        Args:
            path: 经验 JSON 文件路径。
            similarity_threshold: Jaccard 相似度最低命中阈值。
            minimum_shared_terms: 命中所需的最少相同触发词数量。

        Raises:
            ValueError: 相似度阈值或共享词数量无效时抛出。
        """
        if not isinstance(similarity_threshold, (int, float)) or not 0 < similarity_threshold <= 1:
            raise ValueError("similarity_threshold must be between 0 and 1")
        if (
            not isinstance(minimum_shared_terms, int)
            or isinstance(minimum_shared_terms, bool)
            or minimum_shared_terms < 1
        ):
            raise ValueError("minimum_shared_terms must be a positive integer")
        self.path = Path(path)
        self.similarity_threshold = float(similarity_threshold)
        self.minimum_shared_terms = minimum_shared_terms

    def save_verified(
        self,
        task: str,
        tool_sequence: Sequence[str],
        evidence_sources: Sequence[str],
    ) -> bool:
        """保存已通过 final 校验的轨迹摘要，不保存任务实例数据。

        Args:
            task: 成功任务文本，仅用于提取通用触发词。
            tool_sequence: 成功执行的工具名称顺序。
            evidence_sources: final checker 接受的来源名称。

        Returns:
            保存新经验时返回 True；触发词不足或经验已存在时返回 False。

        Raises:
            ValueError: 任务、工具序列或证据来源为空或格式不合法时抛出。
            ExperienceStorageError: 文件无效或无法持久化时抛出。
        """
        if not isinstance(task, str) or not task.strip():
            raise ValueError("task must not be empty")
        tools = self._normalize_names(tool_sequence, "tool_sequence")
        evidence = self._normalize_names(evidence_sources, "evidence_sources")
        trigger_terms = self._extract_terms(task)
        if len(trigger_terms) < self.minimum_shared_terms:
            return False

        identity = json.dumps(
            [trigger_terms, tools, evidence], ensure_ascii=False, separators=(",", ":")
        )
        experience_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
        entry = Experience(experience_id, trigger_terms, tools, evidence)
        entries = self._read()
        if any(existing.experience_id == experience_id for existing in entries):
            return False
        entries.append(entry)
        self._write(entries)
        return True

    def find_relevant(self, task: str, limit: int = 3) -> List[Experience]:
        """返回达到关键词相似阈值的已验证经验。

        Args:
            task: 待检索的新任务文本。
            limit: 最多返回的经验数量。

        Returns:
            按相似度降序排列的经验副本。

        Raises:
            ValueError: 任务为空或结果数量不是正整数时抛出。
            ExperienceStorageError: 经验文件无效或无法读取时抛出。
        """
        if not isinstance(task, str) or not task.strip():
            raise ValueError("task must not be empty")
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("limit must be a positive integer")
        query_terms = set(self._extract_terms(task))
        if len(query_terms) < self.minimum_shared_terms:
            return []

        matches = []
        for entry in self._read():
            stored_terms = set(entry.trigger_terms)
            shared_terms = query_terms & stored_terms
            union_terms = query_terms | stored_terms
            similarity = len(shared_terms) / len(union_terms)
            if (
                len(shared_terms) >= self.minimum_shared_terms
                and similarity >= self.similarity_threshold
            ):
                matches.append((similarity, entry))
        matches.sort(key=lambda item: (-item[0], item[1].experience_id))
        return [entry for _, entry in matches[:limit]]

    @classmethod
    def _extract_terms(cls, task: str) -> List[str]:
        """提取稳定的英文词或中文词组并移除常见停用词。

        Args:
            task: 用户任务文本。

        Returns:
            去重并排序的通用触发词列表。
        """
        without_identifiers = re.sub(r"\b[A-Z][A-Z0-9]*-\d+\b", " ", task, flags=re.IGNORECASE)
        terms = re.findall(
            r"[a-z]{3,}|[\u4e00-\u9fff]{2,}", without_identifiers.casefold()
        )
        return sorted({term for term in terms if term not in cls._STOP_WORDS})

    @staticmethod
    def _normalize_names(values: Sequence[str], field: str) -> List[str]:
        """校验并复制非空名称序列。

        Args:
            values: 待校验的字符串序列。
            field: 用于错误信息的字段名。

        Returns:
            去除首尾空白后的字符串列表。

        Raises:
            ValueError: 输入不是非空字符串序列时抛出。
        """
        if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
            raise ValueError(f"{field} must be a non-empty sequence of names")
        normalized = [value.strip() for value in values if isinstance(value, str)]
        if len(normalized) != len(values) or not normalized or any(not name for name in normalized):
            raise ValueError(f"{field} must contain only non-empty names")
        return normalized

    def _read(self) -> List[Experience]:
        """读取并严格校验经验文件结构。

        Returns:
            按保存顺序排列的经验列表。

        Raises:
            ExperienceStorageError: 文件无法读取、解析或违反数据契约时抛出。
        """
        if not self.path.exists():
            return []
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ExperienceStorageError(f"could not read {self.path}") from error
        if not isinstance(payload, dict) or set(payload) != {"version", "experiences"}:
            raise ExperienceStorageError("experience file has an invalid top-level structure")
        if payload["version"] != 1 or not isinstance(payload["experiences"], list):
            raise ExperienceStorageError("experience file version or entries are invalid")

        entries = []
        for item in payload["experiences"]:
            if not isinstance(item, dict) or set(item) != {
                "id", "trigger_terms", "tool_sequence", "evidence_sources", "verified"
            }:
                raise ExperienceStorageError("experience entry has an invalid structure")
            if item["verified"] is not True:
                raise ExperienceStorageError("only verified experiences may be stored")
            try:
                trigger_terms = self._normalize_names(item["trigger_terms"], "trigger_terms")
                tool_sequence = self._normalize_names(item["tool_sequence"], "tool_sequence")
                evidence_sources = self._normalize_names(
                    item["evidence_sources"], "evidence_sources"
                )
            except (TypeError, ValueError) as error:
                raise ExperienceStorageError("experience entry contains invalid names") from error
            experience_id = item["id"]
            if not isinstance(experience_id, str) or not experience_id:
                raise ExperienceStorageError("experience entry ID must be non-empty text")
            entries.append(
                Experience(experience_id, trigger_terms, tool_sequence, evidence_sources)
            )
        return entries

    def _write(self, entries: Sequence[Experience]) -> None:
        """原子替换经验 JSON，避免写入不完整数据。

        Args:
            entries: 需要持久化的已验证经验列表。

        Raises:
            ExperienceStorageError: 文件目录或内容无法写入时抛出。
        """
        temporary_path = None
        payload: Dict[str, object] = {
            "version": 1,
            "experiences": [
                {
                    "id": entry.experience_id,
                    "trigger_terms": entry.trigger_terms,
                    "tool_sequence": entry.tool_sequence,
                    "evidence_sources": entry.evidence_sources,
                    "verified": True,
                }
                for entry in entries
            ],
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent, delete=False
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                json.dump(payload, temporary_file, ensure_ascii=False, indent=2)
                temporary_file.write("\n")
            os.replace(temporary_path, self.path)
        except OSError as error:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise ExperienceStorageError(f"could not write {self.path}") from error


def render_experiences(experiences: Sequence[Experience]) -> str:
    """将检索命中的经验整理为限制适用范围的模型背景。

    Args:
        experiences: 当前任务命中的经验条目。

    Returns:
        可加入 system context 的经验提示；无命中时返回空字符串。
    """
    if not experiences:
        return ""
    lines = [
        "Verified experience hints from similar tasks. Use only if applicable, "
        "prefer matching tools in the current ordered plan, adapt all arguments "
        "to the current request, use actual values from prior tool observations "
        "in later planning turns, and verify every result."
    ]
    for entry in experiences:
        lines.append(
            "- Trigger terms: "
            + ", ".join(entry.trigger_terms)
            + "; validated tool sequence: "
            + " -> ".join(entry.tool_sequence)
            + "; evidence: "
            + ", ".join(entry.evidence_sources)
            + "."
        )
    return "\n".join(lines)