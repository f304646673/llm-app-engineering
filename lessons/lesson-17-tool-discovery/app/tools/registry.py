import json
import re
from typing import Dict

from app.console import print_process


class ToolExecutionError(ValueError):
    """表示工具名称或参数无法安全执行。"""


class ToolRegistry:
    """仅分发应用显式注册的本地客服工具。"""

    def __init__(self, secret: str = ""):
        """初始化只读订单数据和日志脱敏配置。

        Args:
            secret: 需要从流程日志中遮盖的凭据。
        """
        self._secret = secret
        self._orders = {
            "ORD-1001": {
                "order_id": "ORD-1001",
                "status": "shipped",
                "tracking_number": "TRK-1001",
                "estimated_delivery": "2026-12-18",
            },
            "ORD-1002": {
                "order_id": "ORD-1002",
                "status": "delivered",
                "tracking_number": "TRK-1002",
                "estimated_delivery": "2026-12-10",
            },
        }
        self._shipments = {
            "TRK-1001": {"tracking_number": "TRK-1001", "status": "in_transit"},
            "TRK-1002": {"tracking_number": "TRK-1002", "status": "delivered"},
        }
        self._return_policy = {
            "standard": "Unused items may be returned within 30 days of delivery."
        }

    def descriptions(self, tool_names=None) -> str:
        """返回指定候选工具的名称、用途和参数说明。

        Args:
            tool_names: 可选工具名称序列；省略时列出全部已注册工具。

        Returns:
            可直接加入 system context 的工具描述文本。
        """
        descriptions = {
            "lookup_order": "Look up order status and its tracking number. Example IDs: ORD-1001 and ORD-1002.",
            "lookup_shipment": "Look up tracking details. Example tracking numbers: TRK-1001 and TRK-1002.",
            "lookup_return_policy": "Look up return and refund terms using topic='standard'.",
        }
        names = list(descriptions) if tool_names is None else list(tool_names)
        unknown = set(names) - set(descriptions)
        if unknown:
            raise ToolExecutionError(f"unknown tools in candidate list: {', '.join(sorted(unknown))}")
        return "\n".join(
            f"Available tool: {name}. {descriptions[name]}" for name in names
        )

    def execute(self, name: str, arguments: Dict[str, object]) -> Dict[str, object]:
        """校验请求后执行一个已注册的本地工具。

        Args:
            name: 模型请求的工具名称。
            arguments: 工具参数对象。

        Returns:
            订单记录副本；订单格式正确但不存在时返回 found=False。

        Raises:
            ToolExecutionError: 工具未知或参数结构、类型不合法时抛出。
        """
        print_process(
            f"工具调用开始 name={name} arguments="
            f"{json.dumps(arguments, ensure_ascii=False, sort_keys=True, default=str)}",
            self._secret,
        )
        try:
            if name == "lookup_order":
                if not isinstance(arguments, dict) or set(arguments) != {"order_id"}:
                    raise ToolExecutionError("lookup_order requires only order_id")
                order_id = arguments["order_id"]
                if not isinstance(order_id, str) or not re.fullmatch(r"ORD-[0-9]{4}", order_id):
                    raise ToolExecutionError("order_id must match ORD-1234")
                order = self._orders.get(order_id)
                result = (
                    {"order_id": order_id, "found": False}
                    if order is None
                    else dict(order, found=True)
                )
            elif name == "lookup_shipment":
                if not isinstance(arguments, dict) or set(arguments) != {"tracking_number"}:
                    raise ToolExecutionError("lookup_shipment requires only tracking_number")
                tracking_number = arguments["tracking_number"]
                if not isinstance(tracking_number, str) or not re.fullmatch(r"TRK-[0-9]{4}", tracking_number):
                    raise ToolExecutionError("tracking_number must match TRK-1234")
                shipment = self._shipments.get(tracking_number)
                result = (
                    {"tracking_number": tracking_number, "found": False}
                    if shipment is None
                    else dict(shipment, found=True)
                )
            elif name == "lookup_return_policy":
                if not isinstance(arguments, dict) or set(arguments) != {"topic"}:
                    raise ToolExecutionError("lookup_return_policy requires only topic")
                topic = arguments["topic"]
                if topic != "standard":
                    raise ToolExecutionError("topic must be standard")
                result = {"topic": topic, "policy": self._return_policy[topic]}
            else:
                raise ToolExecutionError("unknown tool")
        except ToolExecutionError as error:
            print_process(f"工具执行失败 name={name} error={error}", self._secret)
            raise

        print_process(
            f"工具执行完成 name={name} result="
            f"{json.dumps(result, ensure_ascii=False, sort_keys=True)}",
            self._secret,
        )
        return result