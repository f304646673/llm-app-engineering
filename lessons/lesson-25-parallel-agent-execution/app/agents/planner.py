import json
import re
from dataclasses import dataclass
from typing import Dict, Mapping, Optional, Protocol, Sequence, Tuple

from app.console import print_context, print_process
from app.context import ContextBuilder
from app.task import TaskContract


class TaskPlanError(ValueError):
    """表示 Manager 生成的子任务计划不符合协作契约。"""


@dataclass(frozen=True)
class WorkerSpec:
    """描述一个已登记 Worker 的能力和输入来源约束。"""

    name: str
    description: str
    allowed_tool: str
    input_key: str
    claim_prefix: str
    contract_field: Optional[str] = None
    required_claim: Optional[str] = None
    required_worker: Optional[str] = None


class WorkerCatalog:
    """为 Manager 提供有限且带工具边界的 Worker 能力目录。"""

    def __init__(self, workers: Optional[Sequence[WorkerSpec]] = None):
        """创建 Worker 白名单并拒绝重复或不完整的登记项。

        Args:
            workers: 可选的 Worker 描述序列；缺省使用订单与配送角色。

        Raises:
            ValueError: Worker 名称重复或字段为空时抛出。
        """
        defaults = workers if workers is not None else (
            WorkerSpec(
                "order_specialist",
                "Looks up the requested order and provides its registered facts.",
                "lookup_order",
                "order_id",
                claim_prefix="order",
                contract_field="order_id",
            ),
            WorkerSpec(
                "shipping_specialist",
                "Looks up shipment details using a tracking number from a dependency.",
                "lookup_shipment",
                "tracking_number",
                claim_prefix="shipping",
                required_claim="order.tracking_number",
                required_worker="order_specialist",
            ),
            WorkerSpec(
                "policy_specialist",
                "Looks up the registered return policy without depending on order data.",
                "lookup_return_policy",
                "policy_code",
                claim_prefix="policy",
            ),
        )
        self._workers = {}
        for worker in defaults:
            values = (
                worker.name,
                worker.description,
                worker.allowed_tool,
                worker.input_key,
                worker.claim_prefix,
            )
            if not all(isinstance(value, str) and value.strip() for value in values):
                raise ValueError("worker catalog entries must contain non-empty text")
            if worker.name in self._workers:
                raise ValueError(f"duplicate worker name: {worker.name}")
            self._workers[worker.name] = worker

    def get(self, name: str) -> WorkerSpec:
        """按名称查找登记 Worker。

        Args:
            name: Worker 的稳定名称。

        Returns:
            对应的能力和工具约束。

        Raises:
            TaskPlanError: 名称不在 Worker 白名单中时抛出。
        """
        try:
            return self._workers[name]
        except KeyError as error:
            raise TaskPlanError(f"unknown worker: {name}") from error

    def values(self) -> Tuple[WorkerSpec, ...]:
        """按登记顺序返回可供 Manager 选择的 Worker。

        Returns:
            Worker 能力描述的不可变序列。
        """
        return tuple(self._workers.values())

    def prompt_text(self) -> str:
        """生成包含 Worker 能力与唯一工具授权的提示文本。

        Returns:
            可直接加入 Manager system context 的目录文本。
        """
        return "\n".join(
            f"- {worker.name}: {worker.description} Allowed tool: "
            f"{worker.allowed_tool}; required input: {worker.input_key}."
            for worker in self.values()
        )


@dataclass(frozen=True)
class PlannedTask:
    """保存通过整图验证的单个 Worker 子任务。"""

    task_id: str
    worker: str
    objective: str
    input_data: Dict[str, object]
    depends_on: Tuple[str, ...]

    def to_payload(self) -> Dict[str, object]:
        """返回供再次校验或记录的普通任务字典。

        Returns:
            与任务计划 JSON schema 对应的字典。
        """
        return {
            "id": self.task_id,
            "worker": self.worker,
            "objective": self.objective,
            "input_data": dict(self.input_data),
            "depends_on": list(self.depends_on),
        }


@dataclass(frozen=True)
class TaskPlan:
    """保存 Manager 对父任务目标生成的有序子任务图。"""

    goal: str
    tasks: Tuple[PlannedTask, ...]


class TaskPlanner(Protocol):
    """定义按任务契约与 Worker 目录生成计划的接口。"""

    def plan(self, contract: TaskContract, catalog: WorkerCatalog) -> TaskPlan:
        """生成并返回一个经过 schema 验证的任务计划。

        Args:
            contract: 完整的父任务目标和约束。
            catalog: 本次允许选择的 Worker 白名单。

        Returns:
            经过完整验证的有序任务图。
        """


class TaskPlanParser:
    """解析并在工具执行前验证完整 Manager 任务图。"""

    _TASK_ID = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
    _MAX_TASKS = 4

    @classmethod
    def parse(
        cls, response: str, contract: TaskContract, catalog: WorkerCatalog
    ) -> TaskPlan:
        """解析严格 JSON 响应并验证 schema、依赖和 Worker 输入。

        Args:
            response: Manager 返回的 JSON 文本。
            contract: 当前父任务契约。
            catalog: 当前允许的 Worker 目录。

        Returns:
            通过校验的任务计划。

        Raises:
            TaskPlanError: JSON、schema、任务顺序或能力约束无效时抛出。
        """
        if not isinstance(response, str):
            raise TaskPlanError("task plan response must be text")
        try:
            payload = json.loads(response)
        except json.JSONDecodeError as error:
            raise TaskPlanError("task plan must be valid JSON") from error
        if not isinstance(payload, dict) or set(payload) != {"type", "goal", "tasks"}:
            raise TaskPlanError("task plan has an invalid structure")
        if payload["type"] != "task_plan":
            raise TaskPlanError('task plan type must be "task_plan"')
        if payload["goal"] != contract.goal:
            raise TaskPlanError("task plan goal must match the task contract")
        raw_tasks = payload["tasks"]
        if not isinstance(raw_tasks, list) or not 1 <= len(raw_tasks) <= cls._MAX_TASKS:
            raise TaskPlanError(f"task plan must contain 1 to {cls._MAX_TASKS} tasks")

        tasks = []
        workers_by_id = {}
        earlier_ids = set()
        for raw_task in raw_tasks:
            if not isinstance(raw_task, dict) or set(raw_task) != {
                "id", "worker", "objective", "input_data", "depends_on"
            }:
                raise TaskPlanError("task has an invalid structure")
            task_id = raw_task["id"]
            worker_name = raw_task["worker"]
            objective = raw_task["objective"]
            input_data = raw_task["input_data"]
            depends_on = raw_task["depends_on"]
            if not isinstance(task_id, str) or not cls._TASK_ID.fullmatch(task_id):
                raise TaskPlanError("task id has an invalid format")
            if task_id in earlier_ids:
                raise TaskPlanError(f"duplicate task id: {task_id}")
            if not isinstance(objective, str) or not objective.strip():
                raise TaskPlanError("task objective must be non-empty text")
            if not isinstance(input_data, dict):
                raise TaskPlanError("task input_data must be an object")
            if not isinstance(depends_on, list) or not all(
                isinstance(dependency, str) for dependency in depends_on
            ):
                raise TaskPlanError("depends_on must be a list of task IDs")
            if len(set(depends_on)) != len(depends_on):
                raise TaskPlanError(f"task {task_id} has duplicate dependencies")
            if any(dependency not in earlier_ids for dependency in depends_on):
                raise TaskPlanError(
                    f"task {task_id} dependencies must refer to earlier tasks"
                )
            spec = catalog.get(worker_name) if isinstance(worker_name, str) else None
            if spec is None:
                raise TaskPlanError("task worker must be a registered name")
            cls._ensure_json(input_data, task_id)
            cls._validate_input(
                task_id,
                input_data,
                set(depends_on),
                contract,
                spec,
                workers_by_id,
            )
            task = PlannedTask(
                task_id, worker_name, objective.strip(), dict(input_data), tuple(depends_on)
            )
            tasks.append(task)
            earlier_ids.add(task_id)
            workers_by_id[task_id] = worker_name
        return TaskPlan(contract.goal, tuple(tasks))

    @classmethod
    def validate(
        cls, plan: TaskPlan, contract: TaskContract, catalog: WorkerCatalog
    ) -> TaskPlan:
        """重新验证 Planner 返回值，避免协调器信任未验证的计划对象。

        Args:
            plan: Planner 返回的任务计划。
            contract: 当前父任务契约。
            catalog: 当前允许的 Worker 目录。

        Returns:
            根据原始字段重新构建的可信任务计划。

        Raises:
            TaskPlanError: 返回值类型或任意任务约束不合法时抛出。
        """
        if not isinstance(plan, TaskPlan):
            raise TaskPlanError("planner must return a TaskPlan")
        payload = {
            "type": "task_plan",
            "goal": plan.goal,
            "tasks": [
                task.to_payload() if isinstance(task, PlannedTask) else task
                for task in plan.tasks
            ],
        }
        return cls.parse(json.dumps(payload, ensure_ascii=False), contract, catalog)

    @classmethod
    def _validate_input(
        cls,
        task_id: str,
        input_data: Mapping[str, object],
        dependencies: set,
        contract: TaskContract,
        spec: WorkerSpec,
        workers_by_id: Mapping[str, str],
    ) -> None:
        """确保 Worker 输入只来自契约或显式依赖 handoff。

        Args:
            task_id: 当前子任务 ID。
            input_data: Manager 生成的输入对象。
            dependencies: 当前任务声明的前置任务 ID 集合。
            contract: 父任务契约。
            spec: 当前 Worker 的输入来源规则。
            workers_by_id: 已验证的前序任务及其 Worker 映射。

        Raises:
            TaskPlanError: 输入键、值或引用来源偏离能力契约时抛出。
        """
        if set(input_data) != {spec.input_key}:
            raise TaskPlanError(
                f"worker {spec.name} requires only input {spec.input_key}"
            )
        input_value = input_data[spec.input_key]
        if spec.contract_field is not None:
            expected = getattr(contract, spec.contract_field)
            if not isinstance(expected, str) or input_value != expected:
                raise TaskPlanError(
                    f"worker {spec.name} input must match contract {spec.contract_field}"
                )
        if spec.required_claim is not None:
            reference = input_value.get("$from_task") if isinstance(input_value, dict) else None
            if not isinstance(reference, dict) or set(reference) != {"task_id", "claim"}:
                raise TaskPlanError(
                    f"worker {spec.name} input must reference {spec.required_claim}"
                )
            source_id = reference["task_id"]
            if (
                reference["claim"] != spec.required_claim
                or source_id not in dependencies
                or workers_by_id.get(source_id) != spec.required_worker
            ):
                raise TaskPlanError(
                    f"worker {spec.name} input reference must come from its declared dependency"
                )
        cls._validate_references(input_data, dependencies, task_id)

    @classmethod
    def _validate_references(
        cls, value: object, dependencies: set, task_id: str
    ) -> None:
        """递归检查 handoff 引用 schema 和依赖声明。

        Args:
            value: 当前输入值或其嵌套容器。
            dependencies: 当前任务显式声明的依赖。
            task_id: 当前任务 ID。

        Raises:
            TaskPlanError: 引用结构无效或引用未声明依赖时抛出。
        """
        if isinstance(value, dict):
            if "$from_task" in value:
                if set(value) != {"$from_task"}:
                    raise TaskPlanError("handoff reference cannot have extra fields")
                reference = value["$from_task"]
                if not isinstance(reference, dict) or set(reference) != {"task_id", "claim"}:
                    raise TaskPlanError("handoff reference has an invalid structure")
                source_id = reference["task_id"]
                claim = reference["claim"]
                if not isinstance(source_id, str) or not isinstance(claim, str) or not claim:
                    raise TaskPlanError("handoff reference fields must be non-empty text")
                if source_id not in dependencies or source_id == task_id:
                    raise TaskPlanError("handoff reference must name a declared dependency")
                return
            for nested_value in value.values():
                cls._validate_references(nested_value, dependencies, task_id)
        elif isinstance(value, list):
            for nested_value in value:
                cls._validate_references(nested_value, dependencies, task_id)

    @staticmethod
    def _ensure_json(value: object, task_id: str) -> None:
        """拒绝 JSON 之外的数据类型和非有限数字。

        Args:
            value: 需要序列化验证的任务输入。
            task_id: 当前任务 ID，用于错误提示。

        Raises:
            TaskPlanError: 输入不是有效 JSON 数据时抛出。
        """
        try:
            json.dumps(value, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as error:
            raise TaskPlanError(f"task {task_id} input_data must be JSON data") from error


class LLMTaskPlanner:
    """请求主 Agent 根据契约和 Worker 目录生成动态子任务图。"""

    _INSTRUCTIONS = (
        "You are the manager Agent. Build the smallest task plan that satisfies "
        "the exact task contract. Select only registered workers. Return only JSON "
        'with exactly type="task_plan", goal, and tasks. Copy goal exactly from '
        "the contract. Include 1 to 4 tasks in dependency order; each task has "
        "exactly id, worker, objective, input_data, and depends_on. Use lowercase "
        "task IDs. Never invent input facts. The order specialist must receive the "
        "contract order_id. The shipping specialist must receive tracking_number "
        'as {"$from_task":{"task_id":"...","claim":"order.tracking_number"}} '
        "and declare that source task in depends_on. Only add shipping work when "
        "the goal needs it."
    )

    def __init__(self, client):
        """保存 Manager 使用的模型客户端。

        Args:
            client: 提供 complete(messages) 的模型客户端。
        """
        self.client = client
        self._request_count = 0

    def plan(self, contract: TaskContract, catalog: WorkerCatalog) -> TaskPlan:
        """调用模型并验证主 Agent 输出的完整任务图。

        Args:
            contract: 当前父任务契约。
            catalog: 当前允许选择的 Worker 白名单。

        Returns:
            经过严格 schema 和来源验证的任务计划。

        Raises:
            TaskPlanError: 模型返回的计划无法满足课程协议时抛出。
        """
        background = (
            "Registered worker capabilities:\n"
            f"{catalog.prompt_text()}\n"
            "References may only use claims from a completed declared dependency."
        )
        messages = ContextBuilder(self._INSTRUCTIONS, background).build_messages(
            contract.to_prompt()
        )
        self._request_count += 1
        secret = getattr(getattr(self.client, "settings", None), "api_key", "")
        if not isinstance(secret, str):
            secret = ""
        print_context(self._request_count, messages, secret)
        print_process("LLM manager 生成动态 task plan", secret)
        response = self.client.complete(messages)
        print_process("LLM manager task plan 响应已收到", secret)
        return TaskPlanParser.parse(response, contract, catalog)