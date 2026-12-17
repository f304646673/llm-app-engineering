from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Dict, Optional, Tuple

from app.console import print_process
from app.loop import AgentLoop
from app.model import ModelClient
from app.tools import ToolExecutionError, ToolRegistry


class WorkflowTransitionError(ValueError):
    """表示退款流程尝试了未声明的状态转移。"""


class MissingOrderResultError(RuntimeError):
    """表示调查阶段没有可对应到请求订单的查询事实。"""


class RefundState(str, Enum):
    """退款流程中的可观察阶段。"""

    PENDING = "pending"
    INVESTIGATING = "investigating"
    EVALUATING = "evaluating"
    APPROVED = "approved"
    REJECTED = "rejected"

    @property
    def display_name(self) -> str:
        """返回状态的中文阶段说明，供流程日志和用户输出使用。"""
        return {
            RefundState.PENDING: "待处理",
            RefundState.INVESTIGATING: "调查订单",
            RefundState.EVALUATING: "按退款规则审核",
            RefundState.APPROVED: "已批准",
            RefundState.REJECTED: "已拒绝",
        }[self]


class RefundStateMachine:
    """仅允许退款流程按预定义方向推进。"""

    _TRANSITIONS = {
        RefundState.PENDING: {RefundState.INVESTIGATING},
        RefundState.INVESTIGATING: {RefundState.EVALUATING},
        RefundState.EVALUATING: {RefundState.APPROVED, RefundState.REJECTED},
        RefundState.APPROVED: set(),
        RefundState.REJECTED: set(),
    }

    def __init__(self):
        """将状态机初始化为待处理（pending），并记录初始状态。"""
        self.state = RefundState.PENDING
        self.history = [self.state]

    def transition(self, next_state: RefundState) -> None:
        """执行合法状态转移并追加轨迹。

        Args:
            next_state: 要进入的目标状态。

        Raises:
            WorkflowTransitionError: 当前状态不允许进入目标状态时抛出。
        """
        if next_state not in self._TRANSITIONS[self.state]:
            previous = f"{self.state.value}（{self.state.display_name}）"
            following = f"{next_state.value}（{next_state.display_name}）"
            print_process(
                f"退款状态转移失败 {previous} -> {following}"
            )
            raise WorkflowTransitionError(
                f"invalid refund transition: {previous} -> {following}"
            )
        previous_state = self.state
        self.state = next_state
        self.history.append(next_state)
        print_process(
            "退款状态转移 "
            f"{previous_state.value}（{previous_state.display_name}） -> "
            f"{next_state.value}（{next_state.display_name}）"
        )


@dataclass(frozen=True)
class RefundDecision:
    """保存退款政策决定、原因和完整状态轨迹。"""

    order_id: str
    approved: bool
    reason: str
    state: RefundState
    state_history: Tuple[RefundState, ...]
    model_steps: int


class RefundWorkflow:
    """使用有界 Loop 调查订单，再由代码确定退款资格。"""

    def __init__(self, max_steps: int = 3, as_of: Optional[date] = None):
        """初始化调查上限和用于 30 天规则的日期。

        Args:
            max_steps: 调查阶段允许的最大模型决策次数。
            as_of: 政策计算日期；未提供时使用本地当前日期。
        """
        self._agent_loop = AgentLoop(max_steps=max_steps)
        self._as_of = as_of or date.today()

    def run(
        self,
        client: ModelClient,
        registry: ToolRegistry,
        order_id: str,
        item_unused: bool,
    ) -> RefundDecision:
        """调查订单并运行确定性退款状态机。

        Args:
            client: 返回模型文本的客户端。
            registry: 提供订单查询工具的白名单注册表。
            order_id: 要调查的订单编号。
            item_unused: 商品是否未使用。

        Returns:
            包含批准结果、原因、状态轨迹和模型步数的决定。

        Raises:
            ValueError: 商品使用状态不是布尔值时抛出。
            MissingOrderResultError: 查询结果与请求订单不一致时抛出。
            ToolExecutionError: 订单工具参数或工具名错误时抛出。
        """
        if not isinstance(item_unused, bool):
            raise ValueError("item_unused must be a boolean")

        machine = RefundStateMachine()
        machine.transition(RefundState.INVESTIGATING)
        run_result = self._agent_loop.run(
            client,
            [
                {
                    "role": "system",
                    "content": (
                        "Investigate refund facts only; never decide whether to approve. "
                        "Your first response must be exactly one JSON tool request in "
                        'this format: {"type":"tool_call","name":"lookup_order",'
                        '"arguments":{"order_id":"<requested order_id>"}}. '
                        "Use the order_id from the user message exactly. After the "
                        "tool result, return a final JSON response with category, "
                        "summary, and sources."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Investigate order {order_id} for a refund request.",
                },
            ],
            registry,
        )
        order_result = next(
            (
                execution.result
                for execution in run_result.tool_executions
                if execution.name == "lookup_order"
            ),
            None,
        )
        if order_result is None:
            order_result = registry.execute(
                "lookup_order", {"order_id": order_id}
            )
        if order_result.get("order_id") != order_id:
            raise MissingOrderResultError(
                "refund investigation returned a different order than requested"
            )

        machine.transition(RefundState.EVALUATING)
        approved, reason = self._evaluate(order_result, item_unused)
        terminal_state = RefundState.APPROVED if approved else RefundState.REJECTED
        machine.transition(terminal_state)
        return RefundDecision(
            order_id=order_id,
            approved=approved,
            reason=reason,
            state=machine.state,
            state_history=tuple(machine.history),
            model_steps=run_result.model_steps,
        )

    def _evaluate(self, order: Dict[str, object], item_unused: bool) -> Tuple[bool, str]:
        """按固定政策评估订单事实。

        Args:
            order: `lookup_order` 返回的订单记录。
            item_unused: 商品是否未使用。

        Returns:
            是否批准及面向用户的确定性原因。
        """
        if not order.get("found"):
            return False, "The order was not found."
        if not item_unused:
            return False, "The item has been used."
        if order.get("status") != "delivered":
            return False, "The order has not been delivered."

        delivered_at = order.get("delivered_at")
        try:
            delivery_date = date.fromisoformat(str(delivered_at))
        except ValueError:
            return False, "The delivery date is missing or invalid."
        age_days = (self._as_of - delivery_date).days
        if age_days < 0:
            return False, "The delivery date is in the future."
        if age_days > 30:
            return False, "The order was delivered more than 30 days ago."
        return True, "The unused item was delivered within the 30-day refund window."