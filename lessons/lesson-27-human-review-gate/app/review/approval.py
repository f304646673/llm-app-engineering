import json

from app.tools.protocol import ToolCallRequest


class ReviewError(ValueError):
    """表示当前工具审核决定或修改参数无效。"""


class HumanReviewGate:
    """在一次工具调用执行前同步批准、修改参数或拒绝。"""

    def decide(self, request, decision, modified_arguments=None):
        """校验人工决定并返回获准的原调用或修改后调用。

        Args:
            request: 模型提出的工具调用。
            decision: approve、modify 或 reject。
            modified_arguments: modify 时提供的 JSON object 参数。

        Returns:
            获准执行的工具调用；reject 时返回 None。

        Raises:
            ReviewError: 决定或修改参数不符合审核协议时抛出。
        """
        if not isinstance(request, ToolCallRequest):
            raise ReviewError("request must be a ToolCallRequest")
        if decision not in {"approve", "modify", "reject"}:
            raise ReviewError("decision must be approve, modify, or reject")
        if decision == "reject":
            if modified_arguments is not None:
                raise ReviewError("reject cannot include modified arguments")
            return None
        if decision == "approve":
            if modified_arguments is not None:
                raise ReviewError("approve cannot include modified arguments")
            return request
        if not isinstance(modified_arguments, dict):
            raise ReviewError("modify requires arguments as a JSON object")
        try:
            normalized_arguments = json.loads(
                json.dumps(modified_arguments, ensure_ascii=False, allow_nan=False)
            )
        except (TypeError, ValueError) as error:
            raise ReviewError("modified arguments must contain only JSON values") from error
        return ToolCallRequest(request.name, normalized_arguments)