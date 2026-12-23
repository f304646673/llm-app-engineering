import json
import re
from dataclasses import asdict, dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class TaskContract:
    """保存规划器执行任务所需的目标、约束、假设和成功条件。"""

    goal: str
    constraints: Tuple[str, ...]
    assumptions: Tuple[str, ...]
    success_criteria: Tuple[str, ...]
    order_id: Optional[str]

    def to_prompt(self) -> str:
        """将契约渲染为可审查的 JSON user message。

        Returns:
            包含完整任务契约字段的 UTF-8 JSON 文本。
        """
        return "Task contract:\n" + json.dumps(
            asdict(self), ensure_ascii=False, indent=2
        )


class TaskContractBuilder:
    """为订单查询示例识别缺失目标信息并创建确定性任务契约。"""

    _ORDER_ID = re.compile(r"\bORD-\d{4}\b", re.IGNORECASE)
    _ORDER_INTENT = re.compile(
        r"\b(order|shipping|tracking|delivery)\b|订单|物流|配送", re.IGNORECASE
    )

    def build(self, request: str) -> Optional[TaskContract]:
        """根据请求生成契约；缺少订单标识时返回 None 要求澄清。

        Args:
            request: 用户原始请求及已补充的澄清内容。

        Returns:
            完整任务契约；订单/物流请求缺少合法订单号时返回 None。

        Raises:
            ValueError: 请求为空或仅包含空白字符时抛出。
        """
        if not isinstance(request, str) or not request.strip():
            raise ValueError("request must not be empty")
        normalized_request = request.strip()
        match = self._ORDER_ID.search(normalized_request)
        if self._ORDER_INTENT.search(normalized_request) and match is None:
            return None

        order_id = match.group(0).upper() if match else None
        assumptions = (
            (f"{order_id} 是用户指定的查询对象，不代表任何预设状态。",)
            if order_id
            else ("目标按用户提供的请求原文解释。",)
        )
        return TaskContract(
            goal=normalized_request,
            constraints=(
                "仅使用注册工具返回的事实，不得臆造订单或物流状态。",
                "只处理本契约声明的目标和订单标识。",
            ),
            assumptions=assumptions,
            success_criteria=(
                "使用工具获取完成目标所需的事实；信息缺失时明确说明。",
                "最终 sources 必须与本次成功执行的工具名称完全一致。",
            ),
            order_id=order_id,
        )


def contract_payload(contract: TaskContract) -> Dict[str, object]:
    """返回不可变契约的普通字典副本，供单元测试或适配层检查。

    Args:
        contract: 已构建的任务契约。

    Returns:
        包含目标、约束、假设、成功条件和订单号的字典。
    """
    return asdict(contract)