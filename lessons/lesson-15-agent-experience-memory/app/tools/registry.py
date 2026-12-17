import json
import logging
import re
from typing import Dict

logger = logging.getLogger(__name__)


class ToolExecutionError(ValueError):
    """表示工具名称或参数无法安全执行。"""


class ToolRegistry:
    """仅分发应用显式注册的本地客服工具。"""

    def __init__(self):
        """初始化只读的订单查询示例数据。"""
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
                "delivered_at": "2026-12-10",
            },
        }
        self._shipments = {
            "TRK-1001": {
                "tracking_number": "TRK-1001",
                "status": "in_transit",
                "last_update": "2026-12-14",
                "estimated_delivery": "2026-12-18",
            },
            "TRK-1002": {
                "tracking_number": "TRK-1002",
                "status": "delivered",
                "last_update": "2026-12-10",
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
            "Use it only when order status is needed. Example IDs: ORD-1001 and ORD-1002. "
            "Available tool: lookup_shipment(tracking_number: string). "
            "Use it when tracking details are needed; example IDs: TRK-1001 and TRK-1002. "
            "When multiple tools are needed, list all steps in execution order in one plan. "
            "For an argument taken from an earlier tool result, use "
            '{"$from_tool":{"tool":"lookup_order","field":"tracking_number"}} '
            "as the argument value. The application resolves it from a successful result."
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
        logger.info(
            "工具调用开始 tool=%s arguments=%s",
            name,
            json.dumps(arguments, ensure_ascii=False, sort_keys=True, default=str),
        )
        try:
            schemas = {
                "lookup_order": ("order_id", r"ORD-[0-9]{4}", self._orders),
                "lookup_shipment": (
                    "tracking_number",
                    r"TRK-[0-9]{4}",
                    self._shipments,
                ),
            }
            if name not in schemas:
                raise ToolExecutionError(f"unknown tool: {name}")
            argument_name, pattern, records = schemas[name]
            if not isinstance(arguments, dict) or set(arguments) != {argument_name}:
                raise ToolExecutionError(f"{name} requires only {argument_name}")
            identifier = arguments[argument_name]
            if not isinstance(identifier, str) or not re.fullmatch(pattern, identifier):
                raise ToolExecutionError(f"{argument_name} has an invalid format")
            record = records.get(identifier)
            result = (
                {argument_name: identifier, "found": False}
                if record is None
                else dict(record, found=True)
            )
        except ToolExecutionError as error:
            logger.warning("工具调用失败 tool=%s reason=%s", name, error)
            raise

        logger.info(
            "工具调用完成 tool=%s result=%s",
            name,
            json.dumps(result, ensure_ascii=False, sort_keys=True, default=str),
        )
        return result