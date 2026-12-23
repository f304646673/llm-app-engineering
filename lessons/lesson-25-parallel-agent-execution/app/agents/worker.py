import json
from dataclasses import asdict
from typing import Dict, Protocol

from app.config import Settings
from app.context import ContextBuilder
from app.console import print_context, print_process
from app.model import ModelClient
from app.task import TaskContract
from app.tools import ToolCallRequest, ToolProtocolError, parse_model_action


class WorkerToolCaller(Protocol):
    """定义专责 worker 请求一个受限工具调用的接口。"""

    def request_tool(
        self,
        worker: str,
        objective: str,
        contract: TaskContract,
        input_data: Dict[str, object],
        allowed_tool: str,
    ) -> ToolCallRequest:
        """依据角色任务生成一个工具调用提案。

        Args:
            worker: 当前专责 Agent 的角色名。
            objective: 协调器分配的目标。
            contract: 完整父任务契约。
            input_data: 当前 worker 获准使用的输入值。
            allowed_tool: 当前 worker 唯一可请求的工具名。

        Returns:
            解析出的工具调用提案。
        """


class LLMWorker:
    """使用角色专属上下文请求模型提出单个受限工具调用。"""

    _ROLE_INSTRUCTIONS = {
        "order_specialist": (
            "You are the order specialist Agent. Work only on the assigned order lookup."
        ),
        "shipping_specialist": (
            "You are the shipping specialist Agent. Work only on the assigned shipment lookup."
        ),
        "policy_specialist": (
            "You are the returns policy specialist Agent. Work only on the assigned policy lookup."
        ),
    }

    def __init__(self, client: ModelClient):
        """初始化两个角色共享的模型传输客户端。

        Args:
            client: 负责模型请求和完整流程日志的客户端。
        """
        self.client = client
        self._request_count = 0

    def request_tool(
        self,
        worker: str,
        objective: str,
        contract: TaskContract,
        input_data: Dict[str, object],
        allowed_tool: str,
    ) -> ToolCallRequest:
        """让角色 Agent 提出一次受限工具调用并严格检查输出。

        Args:
            worker: 当前专责 Agent 的角色名。
            objective: 协调器分配的目标。
            contract: 完整父任务契约。
            input_data: 当前 worker 获准使用的输入值。
            allowed_tool: 当前 worker 唯一可请求的工具名。

        Returns:
            与授权工具和委派输入完全匹配的工具请求。

        Raises:
            ToolProtocolError: 模型输出格式无效、工具未授权或参数偏离委派时抛出。
            ValueError: worker 角色不受支持时抛出。
        """
        if worker not in self._ROLE_INSTRUCTIONS:
            raise ValueError(f"unknown worker role: {worker}")
        instructions = (
            f"{self._ROLE_INSTRUCTIONS[worker]} Return only JSON with exactly "
            'type="tool_call", name, and arguments. You may request only the '
            f"provided tool {allowed_tool!r}, and arguments must exactly equal "
            "the provided input_data. Do not invent facts or claim task completion."
        )
        context = ContextBuilder(
            instructions,
            f"The coordinator executes the proposed call and validates its result. "
            f"Only this worker's one assigned tool is available: {allowed_tool}.",
        )
        worker_input = {
            "worker": worker,
            "objective": objective,
            "task_contract": asdict(contract),
            "input_data": input_data,
            "allowed_tool": allowed_tool,
        }
        messages = context.build_messages(
            json.dumps(worker_input, ensure_ascii=False, sort_keys=True)
        )
        self._request_count += 1
        secret = getattr(getattr(self.client, "settings", None), "api_key", "")
        if not isinstance(secret, str):
            secret = ""
        print_context(self._request_count, messages, secret)
        print_process(
            f"LLM Agent worker={worker} 请求工具提案 allowed={allowed_tool}", secret
        )
        action = parse_model_action(self.client.complete(messages))
        if not isinstance(action, ToolCallRequest):
            raise ToolProtocolError("worker must return one tool_call")
        if action.name != allowed_tool:
            raise ToolProtocolError(
                f"worker {worker} is not allowed to request {action.name}"
            )
        if action.arguments != input_data:
            raise ToolProtocolError(
                f"worker {worker} arguments must match its assigned input"
            )
        print_process(
            f"LLM Agent worker={worker} 提出工具提案 name={action.name}", secret
        )
        return action