import hashlib
import json
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from app.console import print_process
from app.task import TaskContract
from app.tools import ToolExecutionError, ToolRegistry
from app.tools.protocol import ToolProtocolError
from app.agents.worker import WorkerToolCaller


class AgentMergeConflict(ValueError):
    """表示多个专责 Agent 对同一 claim 提供不一致值。"""


@dataclass(frozen=True)
class Subtask:
    """描述协调器分配给一个专责 Agent 的有限任务。"""

    worker: str
    objective: str
    input_data: Dict[str, object]


@dataclass(frozen=True)
class AgentHandoff:
    """保存 worker 交接给协调器的结构化执行结果。"""

    task_id: str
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
            包含任务、worker、输入、claims、来源和状态的字典副本。
        """
        return {
            "task_id": self.task_id,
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
        """严格校验并还原 handoff 数据。

        Args:
            payload: JSON 对象形式的 worker handoff。

        Returns:
            通过结构和字段类型验证的 handoff。

        Raises:
            ValueError: schema、状态或字段类型无效时抛出。
        """
        expected = {
            "task_id", "worker", "parent_goal", "objective", "input_data",
            "status", "claims", "sources", "issue",
        }
        if not isinstance(payload, dict) or set(payload) != expected:
            raise ValueError("handoff has an invalid structure")
        try:
            json.dumps(payload, ensure_ascii=False)
        except (TypeError, ValueError) as error:
            raise ValueError("handoff contains a non-JSON value") from error
        for field in ("task_id", "worker", "parent_goal", "objective"):
            if not isinstance(payload[field], str) or not payload[field].strip():
                raise ValueError(f"handoff {field} must be non-empty text")
        if not isinstance(payload["status"], str) or payload["status"] not in {
            "completed",
            "skipped",
            "failed",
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
        if payload["status"] == "completed" and not payload["sources"]:
            raise ValueError("completed handoff requires at least one source")
        if payload["status"] == "completed" and not payload["claims"]:
            raise ValueError("completed handoff requires at least one claim")
        if payload["status"] != "completed" and payload["claims"]:
            raise ValueError("non-completed handoff cannot contain claims")
        return cls(
            task_id=payload["task_id"],
            worker=payload["worker"],
            parent_goal=payload["parent_goal"],
            objective=payload["objective"],
            input_data=dict(payload["input_data"]),
            status=payload["status"],
            claims=dict(payload["claims"]),
            sources=list(payload["sources"]),
            issue=payload["issue"],
        )


@dataclass(frozen=True)
class CoordinatorResult:
    """保存委派轨迹、合并 claims、来源和最终协调状态。"""

    task_id: str
    status: str
    handoffs: List[AgentHandoff]
    claims: Dict[str, object]
    sources: List[str]


class AgentCoordinator:
    """按依赖顺序委派订单与配送查询并安全合并结果。"""

    def __init__(self, worker_caller: Optional[WorkerToolCaller] = None):
        """初始化协调器及可选的角色化模型 worker。

        Args:
            worker_caller: 提出受限工具调用的 LLM worker；缺省时使用确定性演示行为。
        """
        self.worker_caller = worker_caller

    def decompose(self, contract: TaskContract) -> List[Subtask]:
        """将带订单 ID 的任务契约拆成两个有依赖的专业子任务。

        Args:
            contract: 父课 TaskContractBuilder 生成的完整契约。

        Returns:
            按依赖顺序排列的订单查询与配送查询子任务。

        Raises:
            ValueError: 契约缺少合法订单 ID 时抛出。
        """
        if not isinstance(contract, TaskContract) or not contract.order_id:
            raise ValueError("multi-agent shipping task requires a contract order_id")
        return [
            Subtask(
                worker="order_specialist",
                objective="Retrieve the requested order and its tracking number.",
                input_data={"order_id": contract.order_id},
            ),
            Subtask(
                worker="shipping_specialist",
                objective="Retrieve shipping status using the order specialist handoff.",
                input_data={"depends_on": "order_specialist.tracking_number"},
            ),
        ]

    def run(
        self,
        contract: TaskContract,
        registry: ToolRegistry,
        task_id: Optional[str] = None,
    ) -> CoordinatorResult:
        """执行有序委派，校验交接并合并专责结果。

        Args:
            contract: 父课构建的完整任务契约。
            registry: 父课白名单工具注册表。
            task_id: 稳定任务标识；缺省时从订单 ID 派生。

        Returns:
            完整结果或因配送输入缺失形成的 partial 结果。

        Raises:
            ValueError: 契约或 task ID 无效时抛出。
            ToolExecutionError: worker 所需的本地工具执行失败时抛出。
            AgentMergeConflict: 交接对同一 claim 的值不一致时抛出。
        """
        subtasks = self.decompose(contract)
        resolved_task_id = task_id or self._task_id(contract.order_id)
        if not isinstance(resolved_task_id, str) or not resolved_task_id.strip():
            raise ValueError("task_id must be non-empty text")

        order_handoff = self._run_order(
            subtasks[0], contract, registry, resolved_task_id, self.worker_caller
        )
        shipping_handoff = self._run_shipping(
            subtasks[1], contract, order_handoff, registry, resolved_task_id,
            self.worker_caller,
        )
        handoffs = [order_handoff, shipping_handoff]
        merged_claims, merged_sources = self.merge_handoffs(handoffs, resolved_task_id)
        status = "completed" if all(item.status == "completed" for item in handoffs) else "partial"
        print_process(
            f"合并 handoffs={len(handoffs)} status={status} "
            f"claims={merged_claims} sources={merged_sources}"
        )
        return CoordinatorResult(resolved_task_id, status, handoffs, merged_claims, merged_sources)

    def merge_handoffs(
        self, handoffs: Sequence[AgentHandoff], task_id: str
    ) -> tuple[Dict[str, object], List[str]]:
        """验证交接并拒绝重复 claim 的矛盾值。

        Args:
            handoffs: 各专责 Agent 返回的交接序列。
            task_id: 当前父任务 ID。

        Returns:
            按首次出现顺序合并的 claims 和来源名。

        Raises:
            AgentMergeConflict: handoff task ID 不一致或 claim 值冲突时抛出。
            ValueError: 交接数据结构不合法时抛出。
        """
        merged_claims = {}
        merged_sources = []
        for raw_handoff in handoffs:
            handoff = AgentHandoff.from_payload(raw_handoff.to_payload())
            if handoff.task_id != task_id:
                raise AgentMergeConflict(
                    f"handoff task ID mismatch: expected {task_id}, got {handoff.task_id}"
                )
            if handoff.status == "failed":
                raise ValueError(f"worker {handoff.worker} failed: {handoff.issue or 'unknown'}")
            for claim, value in handoff.claims.items():
                if claim in merged_claims and merged_claims[claim] != value:
                    raise AgentMergeConflict(f"conflicting claim: {claim}")
                merged_claims[claim] = value
            for source in handoff.sources:
                if source not in merged_sources:
                    merged_sources.append(source)
        return merged_claims, merged_sources

    @staticmethod
    def _run_order(
        subtask: Subtask,
        contract: TaskContract,
        registry: ToolRegistry,
        task_id: str,
        worker_caller: Optional[WorkerToolCaller] = None,
    ) -> AgentHandoff:
        """运行订单专责并返回带来源的结构化 handoff。

        Args:
            subtask: 订单专责子任务。
            contract: 父任务契约。
            registry: 白名单工具注册表。
            task_id: 当前父任务 ID。

        Returns:
            completed 或 failed 状态的订单 handoff。

        Raises:
            ToolExecutionError: 订单工具参数或执行边界失败时抛出。
        """
        print_process(
            f"委派 worker={subtask.worker} objective={subtask.objective} "
            f"input={subtask.input_data}"
        )
        if worker_caller is None:
            tool_name = "lookup_order"
            tool_arguments = subtask.input_data
        else:
            action = worker_caller.request_tool(
                subtask.worker,
                subtask.objective,
                contract,
                subtask.input_data,
                "lookup_order",
            )
            tool_name = action.name
            tool_arguments = action.arguments
        result = registry.execute(tool_name, tool_arguments)
        print_process(f"worker={subtask.worker} tool=lookup_order result={result}")
        if not result.get("found"):
            return AgentHandoff(
                task_id, subtask.worker, contract.goal, subtask.objective,
                subtask.input_data, "failed", {}, [], "order not found",
            )
        claims = {
            f"order.{key}": value
            for key, value in result.items()
            if key != "found"
        }
        handoff = AgentHandoff(
            task_id, subtask.worker, contract.goal, subtask.objective,
            subtask.input_data, "completed", claims, ["lookup_order"],
        )
        print_process(f"handoff worker={handoff.worker} status={handoff.status}")
        return handoff

    @staticmethod
    def _run_shipping(
        subtask: Subtask,
        contract: TaskContract,
        order_handoff: AgentHandoff,
        registry: ToolRegistry,
        task_id: str,
        worker_caller: Optional[WorkerToolCaller] = None,
    ) -> AgentHandoff:
        """只使用订单 handoff 中实际提供的 tracking number 查询配送。

        Args:
            subtask: 配送专责子任务。
            contract: 父任务契约。
            order_handoff: 前序订单专责的结构化结果。
            registry: 白名单工具注册表。
            task_id: 当前父任务 ID。

        Returns:
            completed 或 skipped 状态的配送 handoff。

        Raises:
            ToolExecutionError: 配送工具参数或执行边界失败时抛出。
        """
        tracking_number = order_handoff.claims.get("order.tracking_number")
        input_data = {"tracking_number": tracking_number} if tracking_number else {}
        if order_handoff.status != "completed" or not isinstance(tracking_number, str):
            handoff = AgentHandoff(
                task_id, subtask.worker, contract.goal, subtask.objective,
                input_data, "skipped", {}, [], "tracking number unavailable",
            )
            print_process(f"handoff worker={handoff.worker} status={handoff.status} issue={handoff.issue}")
            return handoff
        print_process(
            f"委派 worker={subtask.worker} objective={subtask.objective} "
            f"input={input_data}"
        )
        if worker_caller is None:
            tool_name = "lookup_shipment"
            tool_arguments = input_data
        else:
            action = worker_caller.request_tool(
                subtask.worker,
                subtask.objective,
                contract,
                input_data,
                "lookup_shipment",
            )
            tool_name = action.name
            tool_arguments = action.arguments
        result = registry.execute(tool_name, tool_arguments)
        print_process(f"worker={subtask.worker} tool=lookup_shipment result={result}")
        if not result.get("found"):
            return AgentHandoff(
                task_id, subtask.worker, contract.goal, subtask.objective,
                input_data, "failed", {}, [], "shipment not found",
            )
        claims = {
            f"shipping.{key}": value
            for key, value in result.items()
            if key != "found"
        }
        handoff = AgentHandoff(
            task_id, subtask.worker, contract.goal, subtask.objective,
            input_data, "completed", claims, ["lookup_shipment"],
        )
        print_process(f"handoff worker={handoff.worker} status={handoff.status}")
        return handoff

    @staticmethod
    def _task_id(order_id: str) -> str:
        """从订单 ID 生成不含任务全文的稳定交接 ID。

        Args:
            order_id: TaskContract 中的订单标识。

        Returns:
            `shipping-` 前缀及短 SHA-256 摘要组成的 ID。
        """
        digest = hashlib.sha256(order_id.encode("utf-8")).hexdigest()[:12]
        return f"shipping-{digest}"