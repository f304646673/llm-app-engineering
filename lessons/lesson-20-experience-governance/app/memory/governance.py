import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence

from app.memory.experience import Experience, ExperienceStorageError, ExperienceStore


@dataclass(frozen=True)
class GovernedExperience:
    """保存经验版本、治理状态和父版本关系。"""

    experience_id: str
    trigger_terms: List[str]
    tool_sequence: List[str]
    evidence_sources: List[str]
    status: str
    revision: int
    superseded_by: str = ""

    def as_experience(self) -> Experience:
        """转换为父课检索提示使用的数据契约。

        Returns:
            不包含治理元数据的 Lesson 15 经验视图。
        """
        return Experience(
            self.experience_id,
            list(self.trigger_terms),
            list(self.tool_sequence),
            list(self.evidence_sources),
        )


class ExperienceGovernance:
    """合并已验证证据，管理冲突版本并过滤退役经验。"""

    _STATUSES = {"active", "superseded", "obsolete"}

    def __init__(
        self,
        path: Path,
        similarity_threshold: float = 0.5,
        minimum_shared_terms: int = 2,
        max_inactive: int = 50,
    ):
        """初始化治理存储和检索/保留策略。

        Args:
            path: 经验 JSON 文件路径。
            similarity_threshold: Jaccard 相似度最低命中阈值。
            minimum_shared_terms: 命中所需的最少相同触发词数量。
            max_inactive: 最多保留的 superseded/obsolete 记录数。

        Raises:
            ValueError: 检索阈值或保留数量无效时抛出。
        """
        ExperienceStore(path, similarity_threshold, minimum_shared_terms)
        if (
            not isinstance(max_inactive, int)
            or isinstance(max_inactive, bool)
            or max_inactive < 0
        ):
            raise ValueError("max_inactive must be a non-negative integer")
        self.path = Path(path)
        self.similarity_threshold = float(similarity_threshold)
        self.minimum_shared_terms = minimum_shared_terms
        self.max_inactive = max_inactive

    def find_relevant(self, task: str, limit: int = 3) -> List[Experience]:
        """只检索达到相似度阈值的 active 经验。

        Args:
            task: 待检索的新任务文本。
            limit: 最多返回的经验数量。

        Returns:
            按相似度降序排列的父课经验契约副本。

        Raises:
            ValueError: 任务为空或结果数量不是正整数时抛出。
            ExperienceStorageError: 存储损坏或不符合数据契约时抛出。
        """
        if not isinstance(task, str) or not task.strip():
            raise ValueError("task must not be empty")
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("limit must be a positive integer")
        query_terms = set(ExperienceStore._extract_terms(task))
        if len(query_terms) < self.minimum_shared_terms:
            return []

        matches = []
        for entry in self._read():
            if entry.status != "active":
                continue
            stored_terms = set(entry.trigger_terms)
            shared_terms = query_terms & stored_terms
            similarity = len(shared_terms) / len(query_terms | stored_terms)
            if (
                len(shared_terms) >= self.minimum_shared_terms
                and similarity >= self.similarity_threshold
            ):
                matches.append((similarity, entry))
        matches.sort(key=lambda item: (-item[0], item[1].experience_id))
        return [entry.as_experience() for _, entry in matches[:limit]]

    def reconcile_verified(
        self,
        task: str,
        tool_sequence: Sequence[str],
        evidence_sources: Sequence[str],
    ) -> str:
        """合并重复证据，或以新验证轨迹取代冲突 active 版本。

        Args:
            task: 成功任务文本，仅用于提取通用触发词。
            tool_sequence: final checker 接受的工具顺序。
            evidence_sources: final checker 接受的证据来源。

        Returns:
            created、merged、duplicate、superseded 或 insufficient_terms。

        Raises:
            ValueError: 输入字段为空或格式不合法时抛出。
            ExperienceStorageError: 存储损坏或无法持久化时抛出。
        """
        if not isinstance(task, str) or not task.strip():
            raise ValueError("task must not be empty")
        tools = ExperienceStore._normalize_names(tool_sequence, "tool_sequence")
        evidence = ExperienceStore._normalize_names(evidence_sources, "evidence_sources")
        terms = ExperienceStore._extract_terms(task)
        if len(terms) < self.minimum_shared_terms:
            return "insufficient_terms"

        entries = self._read()
        same_concept = [entry for entry in entries if entry.trigger_terms == terms]
        active = next((entry for entry in same_concept if entry.status == "active"), None)
        if active is not None and active.tool_sequence == tools:
            merged_evidence = list(active.evidence_sources)
            for source in evidence:
                if source not in merged_evidence:
                    merged_evidence.append(source)
            if merged_evidence == active.evidence_sources:
                return "duplicate"
            entries[entries.index(active)] = GovernedExperience(
                active.experience_id,
                active.trigger_terms,
                active.tool_sequence,
                merged_evidence,
                active.status,
                active.revision,
                active.superseded_by,
            )
            self._write(entries)
            return "merged"

        experience_id = self._identity(terms, tools)
        previous_revision = max((entry.revision for entry in same_concept), default=0)
        matching_version = next(
            (entry for entry in same_concept if entry.experience_id == experience_id), None
        )
        if active is not None:
            entries[entries.index(active)] = GovernedExperience(
                active.experience_id,
                active.trigger_terms,
                active.tool_sequence,
                active.evidence_sources,
                "superseded",
                active.revision,
                experience_id,
            )

        if matching_version is not None:
            entries[entries.index(matching_version)] = GovernedExperience(
                experience_id,
                terms,
                tools,
                self._merge_names(matching_version.evidence_sources, evidence),
                "active",
                max(previous_revision + 1, matching_version.revision + 1),
            )
        else:
            entries.append(
                GovernedExperience(
                    experience_id,
                    terms,
                    tools,
                    evidence,
                    "active",
                    previous_revision + 1,
                )
            )
        self._write(entries)
        if active is not None:
            return "superseded"
        return "reactivated" if matching_version is not None else "created"

    def mark_obsolete(self, experience_id: str) -> None:
        """将指定经验标记为 obsolete，使其立即退出检索。

        Args:
            experience_id: 需要退役的经验 ID。

        Raises:
            KeyError: ID 不存在时抛出。
            ValueError: ID 为空或目标已有非活动状态时抛出。
            ExperienceStorageError: 存储损坏或无法持久化时抛出。
        """
        if not isinstance(experience_id, str) or not experience_id:
            raise ValueError("experience_id must be non-empty text")
        entries = self._read()
        for index, entry in enumerate(entries):
            if entry.experience_id == experience_id:
                if entry.status != "active":
                    raise ValueError("only active experiences can be marked obsolete")
                entries[index] = GovernedExperience(
                    entry.experience_id,
                    entry.trigger_terms,
                    entry.tool_sequence,
                    entry.evidence_sources,
                    "obsolete",
                    entry.revision,
                )
                self._write(entries)
                return
        raise KeyError(experience_id)

    def prune_inactive(self, keep: int = None) -> int:
        """按原始插入顺序清理最旧的非活动经验。

        Args:
            keep: 非活动条目保留上限；默认使用构造参数。

        Returns:
            本次移除的条目数。

        Raises:
            ValueError: 保留数量不是非负整数时抛出。
            ExperienceStorageError: 存储损坏或无法持久化时抛出。
        """
        limit = self.max_inactive if keep is None else keep
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
            raise ValueError("keep must be a non-negative integer")
        entries = self._read()
        inactive_indices = [
            index for index, entry in enumerate(entries) if entry.status != "active"
        ]
        remove_count = max(0, len(inactive_indices) - limit)
        if remove_count:
            removed = set(inactive_indices[:remove_count])
            entries = [entry for index, entry in enumerate(entries) if index not in removed]
            self._write(entries)
        return remove_count

    def list_records(self) -> List[GovernedExperience]:
        """返回全部治理记录的独立副本，供审计和教学展示。

        Returns:
            按存储顺序排列的治理记录。

        Raises:
            ExperienceStorageError: 存储损坏或不符合数据契约时抛出。
        """
        return self._read()

    @staticmethod
    def _identity(terms: Sequence[str], tools: Sequence[str]) -> str:
        """为通用任务和工具顺序生成稳定版本 ID。

        Args:
            terms: 已规范化并排序的任务触发词。
            tools: 已规范化的工具顺序。

        Returns:
            由内容摘要生成的十六位十六进制 ID。
        """
        encoded = json.dumps([terms, tools], ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _merge_names(existing: Sequence[str], incoming: Sequence[str]) -> List[str]:
        """按首次出现顺序去重并合并来源名称。

        Args:
            existing: 已保存的来源名称。
            incoming: 本次验证产生的来源名称。

        Returns:
            保留首次出现顺序的合并列表。
        """
        return list(dict.fromkeys([*existing, *incoming]))

    def _read(self) -> List[GovernedExperience]:
        """读取并校验 v1/v2 经验格式，惰性把 v1 条目视为 active。

        Returns:
            按文件顺序排列的治理记录。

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
        version = payload["version"]
        if version not in (1, 2) or not isinstance(payload["experiences"], list):
            raise ExperienceStorageError("experience file version or entries are invalid")

        records = []
        for item in payload["experiences"]:
            required = {"id", "trigger_terms", "tool_sequence", "evidence_sources", "verified"}
            if version == 2:
                required |= {"status", "revision", "superseded_by"}
            if not isinstance(item, dict) or set(item) != required:
                raise ExperienceStorageError("experience entry has an invalid structure")
            if item["verified"] is not True:
                raise ExperienceStorageError("only verified experiences may be stored")
            try:
                terms = ExperienceStore._normalize_names(item["trigger_terms"], "trigger_terms")
                tools = ExperienceStore._normalize_names(item["tool_sequence"], "tool_sequence")
                sources = ExperienceStore._normalize_names(
                    item["evidence_sources"], "evidence_sources"
                )
            except (TypeError, ValueError) as error:
                raise ExperienceStorageError("experience entry contains invalid names") from error
            experience_id = item["id"]
            if not isinstance(experience_id, str) or not experience_id:
                raise ExperienceStorageError("experience entry ID must be non-empty text")
            status = "active" if version == 1 else item["status"]
            revision = 1 if version == 1 else item["revision"]
            superseded_by = "" if version == 1 else item["superseded_by"]
            if not isinstance(status, str) or status not in self._STATUSES:
                raise ExperienceStorageError("experience status is invalid")
            if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
                raise ExperienceStorageError("experience revision must be a positive integer")
            if not isinstance(superseded_by, str):
                raise ExperienceStorageError("superseded_by must be text")
            records.append(
                GovernedExperience(
                    experience_id, terms, tools, sources, status, revision, superseded_by
                )
            )
        return records

    def _write(self, entries: Sequence[GovernedExperience]) -> None:
        """原子写入 v2 schema，并限制非活动审计记录数量。

        Args:
            entries: 待持久化的治理记录。

        Raises:
            ExperienceStorageError: 目录或文件无法写入时抛出。
        """
        temporary_path = None
        inactive_indices = [
            index for index, entry in enumerate(entries) if entry.status != "active"
        ]
        remove_indices = set(inactive_indices[: max(0, len(inactive_indices) - self.max_inactive)])
        retained = [entry for index, entry in enumerate(entries) if index not in remove_indices]
        payload: Dict[str, object] = {
            "version": 2,
            "experiences": [
                {
                    "id": entry.experience_id,
                    "trigger_terms": entry.trigger_terms,
                    "tool_sequence": entry.tool_sequence,
                    "evidence_sources": entry.evidence_sources,
                    "verified": True,
                    "status": entry.status,
                    "revision": entry.revision,
                    "superseded_by": entry.superseded_by,
                }
                for entry in retained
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