import json
import os
import tempfile
from pathlib import Path
from typing import Dict, List


class MemoryStorageError(RuntimeError):
    """表示长期 Memory 文件无法读取或写入。"""


class LongTermMemoryStore:
    """使用 JSON 文件保存用户明确要求记住的事实。"""

    def __init__(self, path: Path):
        """初始化文件存储位置。

        Args:
            path: 长期事实 JSON 文件路径。
        """
        self.path = Path(path)

    def remember(self, user_id: str, fact: str) -> None:
        """为用户追加一条非空事实并持久化。

        Args:
            user_id: 事实所属的非空用户标识。
            fact: 用户明确要求保存的事实文本。

        Raises:
            ValueError: 用户标识或事实为空时抛出。
            MemoryStorageError: 文件格式无效或无法写入时抛出。
        """
        user_id = user_id.strip()
        fact = fact.strip()
        if not user_id:
            raise ValueError("user_id must not be empty")
        if not fact:
            raise ValueError("fact must not be empty")
        data = self._read()
        data.setdefault(user_id, []).append(fact)
        self._write(data)

    def get_facts(self, user_id: str) -> List[str]:
        """读取指定用户的事实列表副本。

        Args:
            user_id: 要读取的用户标识。

        Returns:
            按保存顺序排列的事实列表。

        Raises:
            MemoryStorageError: 存储文件内容无效时抛出。
        """
        return list(self._read().get(user_id, []))

    def forget(self, user_id: str, index: int) -> str:
        """按从 1 开始的序号删除并返回一条用户事实。

        Args:
            user_id: 事实所属用户。
            index: 用户界面显示的 1-based 序号。

        Returns:
            被删除的事实文本。

        Raises:
            IndexError: 序号超出该用户的事实列表时抛出。
            MemoryStorageError: 存储文件内容无效或无法写入时抛出。
        """
        data = self._read()
        facts = data.get(user_id, [])
        if index < 1 or index > len(facts):
            raise IndexError("fact index is out of range")
        forgotten = facts.pop(index - 1)
        if not facts:
            data.pop(user_id, None)
        self._write(data)
        return forgotten

    def _read(self) -> Dict[str, List[str]]:
        """读取并校验用户事实映射。

        Returns:
            以 user_id 为键、事实列表为值的映射。

        Raises:
            MemoryStorageError: 文件无法读取、解析或结构不符合约定时抛出。
        """
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise MemoryStorageError(f"could not read {self.path}") from error
        if not isinstance(data, dict) or any(
            not isinstance(user_id, str)
            or not isinstance(facts, list)
            or any(not isinstance(fact, str) for fact in facts)
            for user_id, facts in data.items()
        ):
            raise MemoryStorageError("memory file must map user IDs to fact lists")
        return data

    def _write(self, data: Dict[str, List[str]]) -> None:
        """原子替换 JSON 文件，避免写入半截数据。

        Args:
            data: 需要持久化的用户事实映射。

        Raises:
            MemoryStorageError: 文件目录或内容无法写入时抛出。
        """
        temporary_path = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                json.dump(data, temporary_file, ensure_ascii=False, indent=2)
                temporary_file.write("\n")
            os.replace(temporary_path, self.path)
        except OSError as error:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise MemoryStorageError(f"could not write {self.path}") from error