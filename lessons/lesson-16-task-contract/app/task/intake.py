import json
from typing import Callable, Mapping, Optional, Sequence

from app.context import ContextBuilder
from app.console import print_context, print_process
from app.model import ModelClient
from app.task.contract import (
    ClarificationRequest,
    IntakeProtocolError,
    TaskContract,
    TaskContractBuilder,
    UnsupportedTask,
)
from app.tools import ToolRegistry

INTAKE_INSTRUCTIONS = (
    "You are a task-intake assistant. Understand the user's request using only the "
    "registered tool contracts. Extract only values actually supplied by the user. "
    "Choose registered tools in execution order; a prior tool output may satisfy a "
    "later tool input. Ask one concise clarification for the first required input "
    "that is neither known nor produced by an earlier selected tool. Do not ask for "
    "information a registered tool can obtain. Return exactly one JSON object. "
    'For a missing input, use {"status":"clarify","goal":string,"tools":[string],'
    '"known_information":{string:string},"assumptions":[string],'
    '"missing_field":string,"question":string}. For a complete task, use '
    '{"status":"ready","goal":string,"tools":[string],'
    '"known_information":{string:string},"assumptions":[string]}. If no registered '
    'tool can complete the request, use {"status":"unsupported","reason":string}. '
    "Never invent required inputs or claim a task is ready while a required input is missing."
)


class UnsupportedTaskError(ValueError):
    """表示当前请求无法由注册工具目录完成。"""


class IntakeInputError(ValueError):
    """表示用户未提供 intake 所要求的澄清答案。"""


class IntakeLimitError(ValueError):
    """表示任务在允许的澄清轮数内仍未完成。"""


class TaskIntake:
    """通过 LLM 动态澄清任务，并在完成后返回可验证契约。"""

    def __init__(self, max_clarifications: int = 3):
        """初始化 intake 的澄清轮数上限。

        Args:
            max_clarifications: 允许向用户提出的最大问题数。

        Raises:
            ValueError: 上限不是非负整数时抛出。
        """
        if (
            not isinstance(max_clarifications, int)
            or isinstance(max_clarifications, bool)
            or max_clarifications < 0
        ):
            raise ValueError("max_clarifications must be a non-negative integer")
        self.max_clarifications = max_clarifications
        self.contract_builder = TaskContractBuilder()

    def collect(
        self,
        client: ModelClient,
        request: str,
        registry: ToolRegistry,
        input_fn: Optional[Callable[[str], str]] = None,
    ) -> TaskContract:
        """循环解析用户目标并在完整契约形成后返回。

        Args:
            client: intake 与规划共用的模型客户端。
            request: 用户提交的原始自然语言请求。
            registry: 提供工具能力契约的注册表。
            input_fn: 注入测试或终端读取的函数，默认使用内置 input。

        Returns:
            已通过工具输入契约验证的任务契约。

        Raises:
            IntakeInputError: 用户澄清回答为空时抛出。
            IntakeLimitError: 澄清轮数耗尽仍未得到完整契约时抛出。
            IntakeProtocolError: 模型响应违反 intake 协议或工具契约时抛出。
            UnsupportedTaskError: 注册工具不支持当前请求时抛出。
        """
        if not isinstance(request, str) or not request.strip():
            raise ValueError("request must not be empty")
        tool_contracts = registry.task_contracts()
        context_builder = ContextBuilder(
            instructions=INTAKE_INSTRUCTIONS,
            background=(
                "Registered tool contracts:\n"
                + json.dumps(tool_contracts, ensure_ascii=False, indent=2)
            ),
        )
        messages = context_builder.build_messages(
            json.dumps({"original_request": request.strip()}, ensure_ascii=False)
        )
        secret = getattr(getattr(client, "settings", None), "api_key", "")
        if not isinstance(secret, str):
            secret = ""
        read_input = input_fn or input
        clarification_count = 0

        while True:
            model_step = clarification_count + 1
            print_context(model_step, messages, secret)
            print_process(
                f"第 {model_step} 次任务 intake 请求开始；已完成澄清轮数={clarification_count}",
                secret,
            )
            raw_response = client.complete(messages)
            user_supplied_text = "\n".join(
                message["content"]
                for message in messages
                if message.get("role") == "user"
            )
            outcome = self.contract_builder.build(
                raw_response, tool_contracts, user_supplied_text
            )
            if isinstance(outcome, TaskContract):
                print_process(
                    f"任务契约已校验完成；目标={outcome.goal}；工具={outcome.tools}",
                    secret,
                )
                return outcome
            if isinstance(outcome, UnsupportedTask):
                raise UnsupportedTaskError(outcome.reason)
            if not isinstance(outcome, ClarificationRequest):
                raise IntakeProtocolError("unsupported intake result")
            if clarification_count >= self.max_clarifications:
                raise IntakeLimitError(
                    f"task still needs {outcome.missing_field} after "
                    f"{self.max_clarifications} clarification(s)"
                )

            print_process(
                f"任务缺少 {outcome.missing_field}；向用户澄清：{outcome.question}",
                secret,
            )
            answer = read_input("Clarification: ").strip()
            if not answer:
                raise IntakeInputError("clarification answer must not be empty")
            clarification_count += 1
            messages.extend(
                [
                    {"role": "assistant", "content": raw_response},
                    {
                        "role": "user",
                        "content": json.dumps(
                            {
                                "clarification": {
                                    "field": outcome.missing_field,
                                    "question": outcome.question,
                                    "answer": answer,
                                }
                            },
                            ensure_ascii=False,
                        ),
                    },
                ]
            )
            print_process(
                f"已将 {outcome.missing_field} 的用户回答加入下一次 intake 上下文",
                secret,
            )