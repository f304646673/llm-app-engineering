import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence


class CheckpointError(RuntimeError):
    """表示 checkpoint 无法读取、校验、写入或恢复。"""


class CheckpointPaused(RuntimeError):
    """表示规划流程在成功提交工具观察后按请求暂停。"""


@dataclass(frozen=True)
class TaskCheckpoint:
    """保存单个任务的可恢复执行状态。"""

    task_id: str
    original_messages: List[Dict[str, str]]
    messages: List[Dict[str, str]]
    plans: List[Dict[str, object]]
    tool_executions: List[Dict[str, object]]
    observations: List[Dict[str, object]]
    model_steps: int
    status: str = "running"
    response: Optional[Dict[str, object]] = None


class CheckpointStore:
    """以每任务一个原子 JSON 文件保存规划循环 checkpoint。"""

    _MESSAGE_KEYS = {"role", "content"}
    _TOP_LEVEL_KEYS = {
        "version",
        "task_id",
        "original_messages",
        "messages",
        "plans",
        "tool_executions",
        "observations",
        "model_steps",
        "status",
        "response",
    }

    def __init__(self, directory: Path):
        """初始化 checkpoint 目录。

        Args:
            directory: 本地 checkpoint JSON 文件目录。
        """
        self.directory = Path(directory)

    def has(self, task_id: str) -> bool:
        """判断指定任务是否已有 checkpoint。

        Args:
            task_id: 稳定且仅含字母、数字、点、下划线或连字符的任务 ID。

        Returns:
            文件存在时返回 True。

        Raises:
            ValueError: 任务 ID 格式不合法时抛出。
        """
        return self._path(task_id).is_file()

    def start(
        self, task_id: str, messages: Sequence[Dict[str, str]]
    ) -> TaskCheckpoint:
        """创建并原子持久化一个 running checkpoint。

        Args:
            task_id: 当前任务的稳定 ID。
            messages: 原始 system/user 上下文消息。

        Returns:
            已写入的初始 checkpoint。

        Raises:
            ValueError: ID 或消息格式不合法时抛出。
            CheckpointError: task ID 已存在或初始文件无法写入时抛出。
        """
        path = self._path(task_id)
        if path.exists():
            raise CheckpointError(f"checkpoint already exists for task {task_id}")
        normalized_messages = self._validate_messages(messages, "original_messages")
        checkpoint = TaskCheckpoint(
            task_id=task_id,
            original_messages=normalized_messages,
            messages=[dict(message) for message in normalized_messages],
            plans=[],
            tool_executions=[],
            observations=[],
            model_steps=0,
        )
        self.save(checkpoint)
        return checkpoint

    def load(self, task_id: str) -> TaskCheckpoint:
        """读取并严格校验任务 checkpoint。

        Args:
            task_id: 期望恢复的任务 ID。

        Returns:
            已验证的 checkpoint 数据。

        Raises:
            ValueError: ID 格式不合法时抛出。
            CheckpointError: 文件缺失、损坏、版本不支持或 ID 不匹配时抛出。
        """
        path = self._path(task_id)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise CheckpointError(f"checkpoint not found for task {task_id}") from error
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise CheckpointError(f"could not read checkpoint for task {task_id}") from error
        if not isinstance(payload, dict) or set(payload) != self._TOP_LEVEL_KEYS:
            raise CheckpointError("checkpoint has an invalid top-level structure")
        if (
            not isinstance(payload["version"], int)
            or isinstance(payload["version"], bool)
            or payload["version"] != 1
        ):
            raise CheckpointError("checkpoint version is not supported")
        if payload["task_id"] != task_id:
            raise CheckpointError("checkpoint task ID does not match the requested task")

        try:
            original_messages = self._validate_messages(
                payload["original_messages"], "original_messages"
            )
            messages = self._validate_messages(payload["messages"], "messages")
            plans = self._validate_objects(payload["plans"], "plans")
            tool_executions = self._validate_objects(
                payload["tool_executions"], "tool_executions"
            )
            observations = self._validate_objects(payload["observations"], "observations")
        except ValueError as error:
            raise CheckpointError(str(error)) from error
        model_steps = payload["model_steps"]
        status = payload["status"]
        response = payload["response"]
        if not isinstance(model_steps, int) or isinstance(model_steps, bool) or model_steps < 0:
            raise CheckpointError("checkpoint model_steps must be a non-negative integer")
        if not isinstance(status, str) or status not in {"running", "completed"}:
            raise CheckpointError("checkpoint status is invalid")
        if status == "running" and response is not None:
            raise CheckpointError("running checkpoint cannot contain a final response")
        if status == "completed" and not isinstance(response, dict):
            raise CheckpointError("completed checkpoint must contain a final response")
        if len(tool_executions) != len(observations):
            raise CheckpointError("checkpoint tool executions and observations differ")
        if any(
            set(item) != {"name", "result"}
            or not isinstance(item["name"], str)
            or not isinstance(item["result"], dict)
            for item in tool_executions
        ):
            raise CheckpointError("checkpoint contains an invalid tool execution")
        if any(
            set(item) != {"tool", "result"}
            or not isinstance(item["tool"], str)
            or not isinstance(item["result"], dict)
            for item in observations
        ):
            raise CheckpointError("checkpoint contains an invalid observation")
        return TaskCheckpoint(
            task_id,
            original_messages,
            messages,
            plans,
            tool_executions,
            observations,
            model_steps,
            status,
            response,
        )

    def save(self, checkpoint: TaskCheckpoint) -> None:
        """原子写入 running 或 completed checkpoint。

        Args:
            checkpoint: 需要持久化的任务状态。

        Raises:
            ValueError: checkpoint 内容或 ID 格式不合法时抛出。
            CheckpointError: 写入失败时抛出。
        """
        path = self._path(checkpoint.task_id)
        self._validate_messages(checkpoint.original_messages, "original_messages")
        self._validate_messages(checkpoint.messages, "messages")
        self._validate_objects(checkpoint.plans, "plans")
        self._validate_objects(checkpoint.tool_executions, "tool_executions")
        self._validate_objects(checkpoint.observations, "observations")
        if not isinstance(checkpoint.status, str) or checkpoint.status not in {
            "running",
            "completed",
        }:
            raise ValueError("checkpoint status must be running or completed")
        if not isinstance(checkpoint.model_steps, int) or isinstance(
            checkpoint.model_steps, bool
        ) or checkpoint.model_steps < 0:
            raise ValueError("model_steps must be a non-negative integer")
        if checkpoint.status == "running" and checkpoint.response is not None:
            raise ValueError("running checkpoint cannot contain a final response")
        if checkpoint.status == "completed" and not isinstance(checkpoint.response, dict):
            raise ValueError("completed checkpoint requires a final response")

        payload = {
            "version": 1,
            "task_id": checkpoint.task_id,
            "original_messages": checkpoint.original_messages,
            "messages": checkpoint.messages,
            "plans": checkpoint.plans,
            "tool_executions": checkpoint.tool_executions,
            "observations": checkpoint.observations,
            "model_steps": checkpoint.model_steps,
            "status": checkpoint.status,
            "response": checkpoint.response,
        }
        temporary_path = None
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.directory, delete=False
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                json.dump(payload, temporary_file, ensure_ascii=False, indent=2)
                temporary_file.write("\n")
            os.replace(temporary_path, path)
        except (OSError, TypeError, ValueError) as error:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise CheckpointError(f"could not write checkpoint for task {checkpoint.task_id}") from error

    def _path(self, task_id: str) -> Path:
        """验证任务 ID 并返回其 JSON 文件路径。

        Args:
            task_id: 文件名中使用的稳定任务标识。

        Returns:
            checkpoint 文件路径。

        Raises:
            ValueError: ID 为空或包含路径字符时抛出。
        """
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", task_id):
            raise ValueError("task_id must contain only letters, digits, dot, underscore, or hyphen")
        return self.directory / f"{task_id}.json"

    @classmethod
    def _validate_messages(
        cls, messages: Sequence[Dict[str, str]], field: str
    ) -> List[Dict[str, str]]:
        """验证并复制模型消息列表。

        Args:
            messages: 待验证的消息序列。
            field: 用于错误信息的字段名。

        Returns:
            复制后的 role/content 字典列表。

        Raises:
            ValueError: 消息结构或字段类型不符合要求时抛出。
        """
        if not isinstance(messages, list):
            raise ValueError(f"{field} must be a list")
        normalized = []
        for item in messages:
            if (
                not isinstance(item, dict)
                or set(item) != cls._MESSAGE_KEYS
                or not all(isinstance(item[key], str) for key in cls._MESSAGE_KEYS)
            ):
                raise ValueError(f"{field} contains an invalid message")
            normalized.append(dict(item))
        return normalized

    @staticmethod
    def _validate_objects(values: Sequence[Dict[str, object]], field: str) -> List[Dict[str, object]]:
        """验证并复制由 JSON 对象组成的执行列表。

        Args:
            values: 待验证的对象列表。
            field: 用于错误信息的字段名。

        Returns:
            复制后的 JSON 字典列表。

        Raises:
            ValueError: 列表或其中对象类型不合法时抛出。
        """
        if not isinstance(values, list) or not all(isinstance(item, dict) for item in values):
            raise ValueError(f"{field} must be a list of objects")
        try:
            json.dumps(values, ensure_ascii=False)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{field} contains a non-JSON value") from error
        return [dict(item) for item in values]
