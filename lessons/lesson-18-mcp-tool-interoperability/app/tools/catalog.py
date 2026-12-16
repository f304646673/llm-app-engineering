import re
from dataclasses import dataclass
from typing import List, Sequence, Set


@dataclass(frozen=True)
class ToolDescriptor:
    """保存目录中的工具名称、用途、参数说明和发现词项。"""

    name: str
    description: str
    argument_name: str
    trigger_terms: Set[str]


class ToolCatalog:
    """按任务词项从本地工具描述目录中发现候选能力。"""

    def __init__(self, tools=None):
        """初始化默认示例目录或来自协议适配器的工具描述。

        Args:
            tools: 可选工具描述序列；省略时使用本地示例工具。
        """
        self._tools = list(tools) if tools is not None else [
            ToolDescriptor(
                "lookup_order",
                "Look up order status and its tracking number.",
                "order_id",
                {"order", "status", "shipping", "delivery", "订单", "状态", "配送"},
            ),
            ToolDescriptor(
                "lookup_shipment",
                "Look up detailed shipment tracking and delivery estimate.",
                "tracking_number",
                {"tracking", "shipment", "delivery", "物流", "追踪", "配送"},
            ),
            ToolDescriptor(
                "lookup_return_policy",
                "Look up the return and refund policy.",
                "topic",
                {"return", "refund", "policy", "退货", "退款", "政策"},
            ),
        ]

    def discover(self, task: str) -> List[ToolDescriptor]:
        """按共享触发词数量排序并返回与任务相关的候选工具。

        Args:
            task: 任务契约目标或用户原始请求。

        Returns:
            仅包含至少一个共享触发词的候选工具列表。

        Raises:
            ValueError: 任务为空或不是文本时抛出。
        """
        if not isinstance(task, str) or not task.strip():
            raise ValueError("task must not be empty")
        task_terms = set(re.findall(r"[a-z]+|[\u4e00-\u9fff]{2,}", task.casefold()))
        matches = [
            (len(tool.trigger_terms & task_terms), index, tool)
            for index, tool in enumerate(self._tools)
            if tool.trigger_terms & task_terms
        ]
        matches.sort(key=lambda item: (-item[0], item[1]))
        return [tool for _, _, tool in matches]

    @staticmethod
    def render(tools: Sequence[ToolDescriptor]) -> str:
        """将候选工具描述格式化为模型可见的背景文本。

        Args:
            tools: 当前任务发现的候选工具。

        Returns:
            每个候选一行的工具名称、用途和参数提示。
        """
        return "\n".join(
            f"Available tool: {tool.name}({tool.argument_name}: string). {tool.description}"
            for tool in tools
        )