import re
from typing import Dict, List, Optional, Sequence


class ToolExecutionError(ValueError):
    """表示工具名称或参数无法安全执行。"""


class ToolRegistry:
    """仅分发应用显式注册的本地客服工具。"""

    def __init__(self, allowed_tools: Optional[Sequence[str]] = None):
        """初始化只读工具数据及可选的任务工具白名单。

        Args:
            allowed_tools: 契约允许执行的工具名称；None 表示全部注册工具。
        """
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
        self._allowed_tools = (
            None if allowed_tools is None else frozenset(allowed_tools)
        )
        unknown = (
            self._allowed_tools - {"lookup_order", "lookup_shipment"}
            if self._allowed_tools
            else set()
        )
        if unknown:
            raise ValueError(f"unknown allowed tools: {', '.join(sorted(unknown))}")

    def descriptions(self) -> str:
        """返回提供给模型的工具名称、用途和参数说明。

        Returns:
            可直接加入 system context 的工具描述文本。
        """
        descriptions = {
            "lookup_order": (
                "Available tool: lookup_order(order_id: string). "
                "Use it only when order status is needed. Example IDs: ORD-1001 and ORD-1002."
            ),
            "lookup_shipment": (
                "Available tool: lookup_shipment(tracking_number: string). "
                "Use it when tracking details are needed; example IDs: TRK-1001 and TRK-1002."
            ),
        }
        names = descriptions if self._allowed_tools is None else self._allowed_tools
        return " ".join(descriptions[name] for name in sorted(names)) + (
            " When multiple tools are needed, use each tool result to decide the next step."
        )

    def task_contracts(self) -> List[Dict[str, object]]:
        """返回 intake 用于推断必需信息的注册工具输入输出契约。

        Returns:
            包含工具名称、用途、必填参数格式和可产出字段的字典列表。
        """
        contracts = [
            {
                "name": "lookup_order",
                "description": "查询订单状态并返回订单关联的物流信息。",
                "required_inputs": {"order_id": r"ORD-[0-9]{4}"},
                "outputs": [
                    "order_id",
                    "status",
                    "tracking_number",
                    "estimated_delivery",
                    "delivered_at",
                    "found",
                ],
            },
            {
                "name": "lookup_shipment",
                "description": "使用运单号查询物流状态和预计送达时间。",
                "required_inputs": {"tracking_number": r"TRK-[0-9]{4}"},
                "outputs": [
                    "tracking_number",
                    "status",
                    "last_update",
                    "estimated_delivery",
                    "found",
                ],
            },
        ]
        if self._allowed_tools is None:
            return contracts
        return [
            contract for contract in contracts if contract["name"] in self._allowed_tools
        ]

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
        if self._allowed_tools is not None and name not in self._allowed_tools:
            raise ToolExecutionError(f"{name} is not allowed by the task contract")
        argument_name, pattern, records = schemas[name]
        if not isinstance(arguments, dict) or set(arguments) != {argument_name}:
            raise ToolExecutionError(f"{name} requires only {argument_name}")
        identifier = arguments[argument_name]
        if not isinstance(identifier, str) or not re.fullmatch(pattern, identifier):
            raise ToolExecutionError(f"{argument_name} has an invalid format")
        record = records.get(identifier)
        if record is None:
            return {argument_name: identifier, "found": False}
        return dict(record, found=True)