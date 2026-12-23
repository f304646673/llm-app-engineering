import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from app.agents.planner import (
    PlannedTask,
    TaskPlan,
    TaskPlanParser,
    TaskPlanner,
    WorkerCatalog,
)
from app.agents.worker import WorkerToolCaller
from app.console import print_process
from app.task import TaskContract
from app.tools import (
    ToolCallRequest,
    ToolExecutionError,
    ToolProtocolError,
    ToolRegistry,
)


class AgentMergeConflict(ValueError):
    """表示多个 Worker 对同一 claim 提供不一致值或任务归属。"""


@dataclass(frozen=True)
class AgentHandoff:
    """保存 Worker 对父任务及其动态子任务的结构化交接。"""

    task_id: str
    subtask_id: str
    worker: str
    parent_goal: str
    objective: str
    input_data: Dict[str, object]
    status: str
    claims: Dict[str, object]
    sources: List[str]
    issue: Optional[str] = None

    def to_payload(self) -> Dict[str, object]:
        """序列化为可校验的普通 JSON 对象。

        Returns:
            包含父任务、子任务、输入、claims、来源和状态的字典。
        """
        return {
            "task_id": self.task_id,
            "subtask_id": self.subtask_id,
            "worker": self.worker,
            "parent_goal": self.parent_goal,
            "objective": self.objective,
            "input_data": dict(self.input_data),
            "status": self.status,
            "claims": dict(self.claims),
            "sources": list(self.sources),
            "issue": self.issue,
        }

    @classmethod
    def from_payload(cls, payload: Dict[str, object]) -> "AgentHandoff":
        """严格校验并还原动态 handoff 数据。

        Args:
            payload: JSON 对象形式的 Worker handoff。

        Returns:
            通过结构和字段类型验证的 handoff。

        Raises:
            ValueError: schema、状态或字段类型无效时抛出。
        """
        expected = {
            "task_id", "subtask_id", "worker", "parent_goal", "objective",
            "input_data", "status", "claims", "sources", "issue",
        }
        if not isinstance(payload, dict) or set(payload) != expected:
            raise ValueError("handoff has an invalid structure")
        try:
            json.dumps(payload, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as error:
            raise ValueError("handoff contains a non-JSON value") from error
        for field in ("task_id", "subtask_id", "worker", "parent_goal", "objective"):
            if not isinstance(payload[field], str) or not payload[field].strip():
                raise ValueError(f"handoff {field} must be non-empty text")
        if not isinstance(payload["status"], str) or payload["status"] not in {
            "completed", "skipped", "failed"
        }:
            raise ValueError("handoff status is invalid")
        if not isinstance(payload["input_data"], dict) or not isinstance(payload["claims"], dict):
            raise ValueError("handoff input_data and claims must be objects")
        if not isinstance(payload["sources"], list) or not all(
            isinstance(source, str) and source for source in payload["sources"]
        ):
            raise ValueError("handoff sources must be a list of non-empty names")
        if payload["issue"] is not None and not isinstance(payload["issue"], str):
            raise ValueError("handoff issue must be text or null")
        if payload["status"] == "completed" and (not payload["sources"] or not payload["claims"]):
            raise ValueError("completed handoff requires claims and sources")
        if payload["status"] != "completed" and payload["claims"]:
            raise ValueError("non-completed handoff cannot contain claims")
        return cls(
            payload["task_id"],
            payload["subtask_id"],
            payload["worker"],
            payload["parent_goal"],
            payload["objective"],
            dict(payload["input_data"]),
            payload["status"],
            dict(payload["claims"]),
            list(payload["sources"]),
            payload["issue"],
        )


@dataclass(frozen=True)
class CoordinatorResult:
    """保存动态计划、执行 handoffs 和最终合并状态。"""

    task_id: str
    status: str
    plan: TaskPlan
    handoffs: List[AgentHandoff]
    claims: Dict[str, object]
    sources: List[str]


class DynamicAgentCoordinator:
    """验证 Manager 任务图并按依赖顺序分派受限 Worker。"""

    def __init__(
        self,
        planner: TaskPlanner,
        worker_caller: Optional[WorkerToolCaller] = None,
        catalog: Optional[WorkerCatalog] = None,
        max_workers: int = 4,
    ):
        """初始化主 Agent planner、Worker 调用器和白名单目录。

        Args:
            planner: 根据目标生成动态任务图的 Manager。
            worker_caller: 可选的 LLM Worker 调用器；缺省执行本地 demo 提案。
            catalog: 可选的 Worker 能力目录。
            max_workers: 同一依赖层允许同时运行的最大 Worker 数。

        Raises:
            ValueError: 并发上限不是正整数时抛出。
        """
        if not isinstance(max_workers, int) or isinstance(max_workers, bool) or max_workers < 1:
            raise ValueError("max_workers must be a positive integer")
        self.planner = planner
        self.worker_caller = worker_caller
        self.catalog = catalog or WorkerCatalog()
        self.max_workers = min(max_workers, TaskPlanParser._MAX_TASKS)

    def run(
        self,
        contract: TaskContract,
        registry: ToolRegistry,
        task_id: Optional[str] = None,
    ) -> CoordinatorResult:
        """先验证完整动态计划，再串行分派、解析 handoff 并聚合。

        Args:
            contract: 父任务目标和约束。
            registry: 执行已登记本地工具的注册表。
            task_id: 可选稳定父任务 ID。

        Returns:
            动态计划、所有子任务 handoff、claims 和实际来源。

        Raises:
            ValueError: 任务契约或父任务 ID 无效时抛出。
            TaskPlanError: Manager 计划不符合完整任务图契约时抛出。
            ToolProtocolError: Worker 提案超出已授权工具或输入时抛出。
        """
        if not isinstance(contract, TaskContract):
            raise ValueError("contract must be a TaskContract")
        raw_plan = self.planner.plan(contract, self.catalog)
        plan = TaskPlanParser.validate(raw_plan, contract, self.catalog)
        plan_payload = {
            "goal": plan.goal,
            "tasks": [planned_task.to_payload() for planned_task in plan.tasks],
        }
        print_process(
            "动态 task plan 已通过校验 "
            + json.dumps(plan_payload, ensure_ascii=False, sort_keys=True)
        )
        resolved_task_id = task_id or self._task_id(contract)
        if not isinstance(resolved_task_id, str) or not resolved_task_id.strip():
            raise ValueError("task_id must be non-empty text")

        completed_by_id = {}
        handoffs_by_id = {}
        pending = list(plan.tasks)
        while pending:
            ready = [
                planned_task
                for planned_task in pending
                if all(dependency in completed_by_id for dependency in planned_task.depends_on)
            ]
            if not ready:
                raise TaskPlanError("validated task graph has no runnable task")
            ready_ids = [planned_task.task_id for planned_task in ready]
            print_process(
                f"并行批次开始 tasks={ready_ids} workers="
                f"{min(self.max_workers, len(ready))}"
            )
            results_by_id = {}
            with ThreadPoolExecutor(
                max_workers=min(self.max_workers, len(ready))
            ) as executor:
                futures = {
                    executor.submit(
                        self._run_task,
                        planned_task,
                        contract,
                        registry,
                        resolved_task_id,
                        completed_by_id,
                    ): planned_task.task_id
                    for planned_task in ready
                }
                for future, subtask_id in futures.items():
                    results_by_id[subtask_id] = future.result()
            for planned_task in ready:
                handoff = results_by_id[planned_task.task_id]
                handoffs_by_id[planned_task.task_id] = handoff
                completed_by_id[planned_task.task_id] = handoff
                pending.remove(planned_task)
            print_process(f"并行批次汇合 tasks={ready_ids}")
        handoffs = [handoffs_by_id[task.task_id] for task in plan.tasks]

        claims, sources = self.merge_handoffs(handoffs, resolved_task_id, plan)
        status = (
            "completed"
            if all(handoff.status == "completed" for handoff in handoffs)
            else "partial"
        )
        print_process(
            f"动态计划任务数={len(plan.tasks)} handoffs={len(handoffs)} "
            f"status={status} claims={claims} sources={sources}"
        )
        return CoordinatorResult(
            resolved_task_id, status, plan, handoffs, claims, sources
        )

    def merge_handoffs(
        self,
        handoffs: Sequence[AgentHandoff],
        task_id: str,
        plan: Optional[TaskPlan] = None,
    ) -> Tuple[Dict[str, object], List[str]]:
        """验证 handoff 归属并拒绝 claims 冲突。

        Args:
            handoffs: 各动态子任务的结构化交接。
            task_id: 当前父任务 ID。
            plan: 可选的已验证计划，用于核对子任务和 Worker 归属。

        Returns:
            按首次出现顺序合并的 claims 与实际来源名。

        Raises:
            AgentMergeConflict: 父任务归属错误、子任务重复或 claim 冲突时抛出。
            ValueError: handoff schema 无效时抛出。
        """
        merged_claims = {}
        merged_sources = []
        seen_subtasks = set()
        expected_workers = (
            {planned_task.task_id: planned_task.worker for planned_task in plan.tasks}
            if plan is not None
            else None
        )
        for raw_handoff in handoffs:
            handoff = AgentHandoff.from_payload(raw_handoff.to_payload())
            if handoff.task_id != task_id:
                raise AgentMergeConflict(
                    f"handoff task ID mismatch: expected {task_id}, got {handoff.task_id}"
                )
            if handoff.subtask_id in seen_subtasks:
                raise AgentMergeConflict(f"duplicate subtask handoff: {handoff.subtask_id}")
            if expected_workers is not None:
                expected_worker = expected_workers.get(handoff.subtask_id)
                if expected_worker is None or handoff.worker != expected_worker:
                    raise AgentMergeConflict(
                        f"handoff does not match the plan: {handoff.subtask_id}"
                    )
            seen_subtasks.add(handoff.subtask_id)
            for claim, value in handoff.claims.items():
                if claim in merged_claims and merged_claims[claim] != value:
                    raise AgentMergeConflict(f"conflicting claim: {claim}")
                merged_claims[claim] = value
            for source in handoff.sources:
                if source not in merged_sources:
                    merged_sources.append(source)
        if expected_workers is not None and seen_subtasks != set(expected_workers):
            raise AgentMergeConflict("handoffs do not cover the validated plan")
        return merged_claims, merged_sources

    def _run_task(
        self,
        planned_task: PlannedTask,
        contract: TaskContract,
        registry: ToolRegistry,
        task_id: str,
        prior_handoffs: Mapping[str, AgentHandoff],
    ) -> AgentHandoff:
        """解析依赖输入并运行一个已验证子任务。

        Args:
            planned_task: 当前 Worker 子任务。
            contract: 父任务契约。
            registry: 本地工具注册表。
            task_id: 父任务 ID。
            prior_handoffs: 已完成或失败的前序交接。

        Returns:
            completed、failed 或 skipped 状态的结构化 handoff。
        """
        for dependency in planned_task.depends_on:
            prior = prior_handoffs[dependency]
            if prior.status != "completed":
                return self._handoff(
                    planned_task,
                    contract,
                    task_id,
                    {},
                    "skipped",
                    issue=f"dependency {dependency} did not complete",
                )
        try:
            input_data = self._resolve_value(planned_task.input_data, prior_handoffs)
        except _MissingHandoffClaim as error:
            return self._handoff(
                planned_task,
                contract,
                task_id,
                {},
                "skipped",
                issue=str(error),
            )
        spec = self.catalog.get(planned_task.worker)
        print_process(
            f"动态委派 subtask={planned_task.task_id} worker={planned_task.worker} "
            f"objective={planned_task.objective} input={input_data}"
        )
        tool_request = None
        if self.worker_caller is not None:
            tool_request = self.worker_caller.request_tool(
                planned_task.worker,
                planned_task.objective,
                contract,
                input_data,
                spec.allowed_tool,
            )
            if (
                not isinstance(tool_request, ToolCallRequest)
                or tool_request.name != spec.allowed_tool
                or tool_request.arguments != input_data
            ):
                raise ToolProtocolError(
                    f"worker {planned_task.worker} proposal must match its authorized tool and input"
                )
        tool_name = tool_request.name if tool_request is not None else spec.allowed_tool
        tool_arguments = tool_request.arguments if tool_request is not None else input_data
        print_process(f"执行工具 name={tool_name} arguments={tool_arguments}")
        try:
            result = registry.execute(tool_name, tool_arguments)
        except ToolExecutionError as error:
            print_process(f"工具执行失败 name={tool_name} error={error}")
            return self._handoff(
                planned_task,
                contract,
                task_id,
                input_data,
                "failed",
                issue=str(error),
            )
        print_process(
            f"worker={planned_task.worker} tool={tool_name} result={result}"
        )
        if not result.get("found"):
            return self._handoff(
                planned_task,
                contract,
                task_id,
                input_data,
                "failed",
                issue="registered record not found",
            )
        claims = {
            f"{self._claim_prefix(planned_task.worker)}.{key}": value
            for key, value in result.items()
            if key != "found"
        }
        return self._handoff(
            planned_task,
            contract,
            task_id,
            input_data,
            "completed",
            claims=claims,
            sources=[tool_name],
        )

    @classmethod
    def _resolve_value(
        cls, value: object, prior_handoffs: Mapping[str, AgentHandoff]
    ) -> object:
        """将 plan 中的 handoff 引用替换为真实前序 claim 值。

        Args:
            value: 当前输入值或嵌套容器。
            prior_handoffs: 已执行前序任务的 handoff 索引。

        Returns:
            不含引用标记的实际输入值。

        Raises:
            _MissingHandoffClaim: 引用任务未完成或 claim 不存在时抛出。
        """
        if isinstance(value, dict):
            if "$from_task" in value:
                reference = value["$from_task"]
                source_id = reference["task_id"]
                claim = reference["claim"]
                source = prior_handoffs.get(source_id)
                if source is None or source.status != "completed" or claim not in source.claims:
                    raise _MissingHandoffClaim(
                        f"handoff claim unavailable: {source_id}.{claim}"
                    )
                return source.claims[claim]
            return {
                key: cls._resolve_value(nested, prior_handoffs)
                for key, nested in value.items()
            }
        if isinstance(value, list):
            return [cls._resolve_value(item, prior_handoffs) for item in value]
        return value

    @staticmethod
    def _handoff(
        planned_task: PlannedTask,
        contract: TaskContract,
        task_id: str,
        input_data: Dict[str, object],
        status: str,
        claims: Optional[Dict[str, object]] = None,
        sources: Optional[List[str]] = None,
        issue: Optional[str] = None,
    ) -> AgentHandoff:
        """构造当前子任务的结构化 handoff。

        Args:
            planned_task: 当前子任务计划。
            contract: 父任务契约。
            task_id: 父任务 ID。
            input_data: 实际解析后的 Worker 输入。
            status: completed、failed 或 skipped。
            claims: 仅成功执行时由工具结果生成的事实。
            sources: 仅成功执行时实际调用的工具名。
            issue: 失败或跳过的原因。

        Returns:
            满足 handoff schema 的数据对象。
        """
        handoff = AgentHandoff(
            task_id,
            planned_task.task_id,
            planned_task.worker,
            contract.goal,
            planned_task.objective,
            dict(input_data),
            status,
            dict(claims or {}),
            list(sources or []),
            issue,
        )
        print_process(
            f"handoff subtask={handoff.subtask_id} worker={handoff.worker} "
            f"status={handoff.status} claims={handoff.claims} "
            f"sources={handoff.sources} issue={handoff.issue}"
        )
        return handoff

    def _claim_prefix(self, worker: str) -> str:
        """将登记 Worker 映射到稳定的 claim 命名空间。

        Args:
            worker: Worker 白名单名称。

        Returns:
            用于聚合订单或配送事实的前缀。
        """
        return self.catalog.get(worker).claim_prefix

    @staticmethod
    def _task_id(contract: TaskContract) -> str:
        """从任务契约生成稳定且不暴露请求全文的 ID。

        Args:
            contract: 当前父任务契约。

        Returns:
            `orchestration-` 前缀及短 SHA-256 摘要组成的 ID。
        """
        digest = hashlib.sha256(contract.goal.encode("utf-8")).hexdigest()[:12]
        return f"orchestration-{digest}"


class _MissingHandoffClaim(ValueError):
    """表示运行时引用的前序 handoff 或 claim 不存在。"""