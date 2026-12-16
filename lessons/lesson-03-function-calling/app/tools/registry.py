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

    def descriptions(self) -> str:
        """返回提供给模型的工具名称、用途和参数说明。

        Returns:
            可直接加入 system context 的工具描述文本。
        """
        return (
            "Available tool: lookup_order(order_id: string). "
            "Use it only when order status is needed. Example IDs: "
            "ORD-1001 and ORD-1002."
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
            if name != "lookup_order":
                raise ToolExecutionError("unknown tool")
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
        except ToolExecutionError as error:
            print_process(f"工具执行失败 name={name} error={error}", self._secret)
            raise

        print_process(
            f"工具执行完成 name={name} result="
            f"{json.dumps(result, ensure_ascii=False, sort_keys=True)}",
            self._secret,
        )
        return result