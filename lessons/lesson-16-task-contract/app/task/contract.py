import json
import re
from dataclasses import asdict, dataclass
from typing import Dict, Mapping, Sequence, Tuple, Union


class IntakeProtocolError(ValueError):
    """表示 intake 模型响应无法构成安全、完整的任务输入。"""


@dataclass(frozen=True)
class ClarificationRequest:
    """保存 intake 模型针对当前缺项生成的澄清问题。"""

    goal: str
    tools: Tuple[str, ...]
    known_information: Dict[str, str]
    assumptions: Tuple[str, ...]
    missing_field: str
    question: str


@dataclass(frozen=True)
class UnsupportedTask:
    """说明注册工具目录无法支持当前任务。"""

    reason: str


@dataclass(frozen=True)
class TaskContract:
    """保存规划器执行任务所需的目标、输入、工具和验收条件。"""

    goal: str
    tools: Tuple[str, ...]
    known_information: Dict[str, str]
    assumptions: Tuple[str, ...]
    constraints: Tuple[str, ...]
    success_criteria: Tuple[str, ...]

    def to_prompt(self) -> str:
        """将契约渲染为可审查的 JSON user message。

        Returns:
            包含完整任务契约字段的 UTF-8 JSON 文本。
        """
        return "Task contract:\n" + json.dumps(
            asdict(self), ensure_ascii=False, indent=2
        )


IntakeResult = Union[ClarificationRequest, TaskContract, UnsupportedTask]


class TaskContractBuilder:
    """校验动态 intake 响应并构造完整任务契约。"""

    def build(
        self,
        response: str,
        tool_contracts: Sequence[Mapping[str, object]],
        user_supplied_text: str,
    ) -> IntakeResult:
        """解析 intake 响应，并按工具契约验证缺项及输入格式。

        Args:
            response: intake 模型返回的 JSON 文本。
            tool_contracts: 注册工具的名称、必填输入、输出字段和格式。
            user_supplied_text: 用户原始请求及其澄清回答组成的文本。

        Returns:
            需要澄清、已完成的任务契约或不支持任务的判定。

        Raises:
            IntakeProtocolError: JSON、字段、工具名或必需输入不符合契约时抛出。
        """
        payload = self._parse_object(response)
        status = payload.get("status")
        if status == "unsupported":
            self._require_fields(payload, {"status", "reason"})
            reason = self._required_text(payload, "reason")
            return UnsupportedTask(reason)
        if status not in {"clarify", "ready"}:
            raise IntakeProtocolError("status must be clarify, ready, or unsupported")

        expected_fields = (
            {"status", "goal", "tools", "known_information", "assumptions", "missing_field", "question"}
            if status == "clarify"
            else {"status", "goal", "tools", "known_information", "assumptions"}
        )
        self._require_fields(payload, expected_fields)
        goal = self._required_text(payload, "goal")
        tools = self._validate_tools(payload["tools"], tool_contracts)
        known_information = self._validate_information(
            payload["known_information"], user_supplied_text
        )
        assumptions = self._validate_text_list(payload["assumptions"], "assumptions")
        missing_inputs = self._find_missing_inputs(
            tools, known_information, tool_contracts
        )

        if status == "clarify":
            missing_field = self._required_text(payload, "missing_field")
            question = self._required_text(payload, "question")
            if not missing_inputs:
                raise IntakeProtocolError("clarify response has no missing required input")
            expected_tool, expected_field = missing_inputs[0]
            if missing_field != expected_field:
                raise IntakeProtocolError(
                    f"clarification must request {expected_tool}.{expected_field}"
                )
            return ClarificationRequest(
                goal,
                tools,
                known_information,
                assumptions,
                missing_field,
                question,
            )

        if missing_inputs:
            tool_name, field_name = missing_inputs[0]
            raise IntakeProtocolError(
                f"ready response is missing required input {tool_name}.{field_name}"
            )
        return TaskContract(
            goal=goal,
            tools=tools,
            known_information=known_information,
            assumptions=assumptions,
            constraints=(
                "仅使用注册工具返回的事实，不得臆造工具或业务结果。",
                "只处理本契约声明的目标和工具；不得执行未注册工具。",
            ),
            success_criteria=(
                "使用工具获取完成目标所需的事实；信息缺失时明确说明。",
                "最终 sources 必须与本次成功执行的工具名称完全一致。",
            ),
        )

    @staticmethod
    def _parse_object(response: str) -> Dict[str, object]:
        """解析 intake JSON 对象并拒绝其他顶层类型。

        Args:
            response: 模型返回的文本。

        Returns:
            解析后的 JSON 对象。

        Raises:
            IntakeProtocolError: JSON 无效或顶层值不是对象时抛出。
        """
        try:
            payload = json.loads(response)
        except (json.JSONDecodeError, TypeError) as error:
            raise IntakeProtocolError("intake response must be valid JSON") from error
        if not isinstance(payload, dict):
            raise IntakeProtocolError("intake response must be a JSON object")
        return payload

    @staticmethod
    def _require_fields(payload: Mapping[str, object], expected: set) -> None:
        """要求响应字段与对应状态的协议字段完全一致。

        Args:
            payload: 已解析的响应对象。
            expected: 当前状态要求的字段集合。

        Raises:
            IntakeProtocolError: 存在缺少字段或额外字段时抛出。
        """
        if set(payload) != expected:
            missing = sorted(expected - set(payload))
            extra = sorted(set(payload) - expected)
            details = []
            if missing:
                details.append(f"missing fields: {', '.join(missing)}")
            if extra:
                details.append(f"unexpected fields: {', '.join(extra)}")
            raise IntakeProtocolError("; ".join(details))

    @staticmethod
    def _required_text(payload: Mapping[str, object], field: str) -> str:
        """读取非空文本字段。

        Args:
            payload: 已解析的响应对象。
            field: 必需文本字段名。

        Returns:
            去除首尾空白后的字段值。

        Raises:
            IntakeProtocolError: 字段不是非空字符串时抛出。
        """
        value = payload[field]
        if not isinstance(value, str) or not value.strip():
            raise IntakeProtocolError(f"{field} must be a non-empty string")
        return value.strip()

    @staticmethod
    def _validate_tools(
        value: object,
        tool_contracts: Sequence[Mapping[str, object]],
    ) -> Tuple[str, ...]:
        """验证工具选择非空、无重复且全部来自注册目录。

        Args:
            value: 模型选择的工具列表。
            tool_contracts: 注册工具契约。

        Returns:
            按模型指定顺序排列的工具名称。

        Raises:
            IntakeProtocolError: 工具列表无效、重复或含未知工具时抛出。
        """
        if not isinstance(value, list) or not value:
            raise IntakeProtocolError("tools must be a non-empty array")
        names = [item.get("name") for item in tool_contracts]
        if any(not isinstance(tool, str) or not tool.strip() for tool in value):
            raise IntakeProtocolError("tools must contain non-empty strings")
        if len(set(value)) != len(value):
            raise IntakeProtocolError("tools must not contain duplicates")
        unknown = [tool for tool in value if tool not in names]
        if unknown:
            raise IntakeProtocolError(f"unknown tools: {', '.join(unknown)}")
        return tuple(value)

    @staticmethod
    def _validate_information(value: object, user_supplied_text: str) -> Dict[str, str]:
        """验证已知任务输入是非空键和值均为文本的对象。

        Args:
            value: 模型提取的已知输入。
            user_supplied_text: 用户明确提供的原始请求与澄清回答。

        Returns:
            去除键和值首尾空白后的输入副本。

        Raises:
            IntakeProtocolError: 对象结构无效或含空字段时抛出。
        """
        if not isinstance(value, dict):
            raise IntakeProtocolError("known_information must be an object")
        if any(
            not isinstance(key, str)
            or not key.strip()
            or not isinstance(item, str)
            or not item.strip()
            for key, item in value.items()
        ):
            raise IntakeProtocolError(
                "known_information keys and values must be non-empty strings"
            )
        normalized = {key.strip(): item.strip() for key, item in value.items()}
        user_text = user_supplied_text.casefold()
        invented = [
            field
            for field, item in normalized.items()
            if item.casefold() not in user_text
        ]
        if invented:
            raise IntakeProtocolError(
                f"known input was not provided by the user: {', '.join(invented)}"
            )
        return normalized

    @staticmethod
    def _validate_text_list(value: object, field: str) -> Tuple[str, ...]:
        """验证字符串数组并清理首尾空白。

        Args:
            value: 模型返回的列表。
            field: 列表字段名。

        Returns:
            清理后的字符串元组。

        Raises:
            IntakeProtocolError: 列表元素不是非空文本时抛出。
        """
        if not isinstance(value, list) or any(
            not isinstance(item, str) or not item.strip() for item in value
        ):
            raise IntakeProtocolError(f"{field} must be an array of non-empty strings")
        return tuple(item.strip() for item in value)

    @staticmethod
    def _find_missing_inputs(
        tools: Sequence[str],
        known_information: Mapping[str, str],
        tool_contracts: Sequence[Mapping[str, object]],
    ) -> Tuple[Tuple[str, str], ...]:
        """按计划工具顺序校验必填输入能否从已知信息或前置工具获得。

        Args:
            tools: 模型选择的有序工具名称。
            known_information: 已从用户请求中提取的字段。
            tool_contracts: 注册工具输入及输出字段契约。

        Returns:
            尚无来源的 (tool, field) 元组，保持执行顺序。

        Raises:
            IntakeProtocolError: 已知输入不满足字段格式或工具契约结构无效时抛出。
        """
        contracts = {contract["name"]: contract for contract in tool_contracts}
        available_outputs = set()
        missing = []
        for tool in tools:
            contract = contracts[tool]
            required_inputs = contract.get("required_inputs")
            outputs = contract.get("outputs")
            if not isinstance(required_inputs, dict) or not isinstance(outputs, list):
                raise IntakeProtocolError(f"invalid input contract for {tool}")
            for field, pattern in required_inputs.items():
                if field in known_information:
                    if not isinstance(pattern, str) or not re.fullmatch(
                        pattern, known_information[field]
                    ):
                        raise IntakeProtocolError(
                            f"known input {field} does not match the {tool} format"
                        )
                elif field not in available_outputs:
                    missing.append((tool, field))
            available_outputs.update(outputs)
        return tuple(missing)