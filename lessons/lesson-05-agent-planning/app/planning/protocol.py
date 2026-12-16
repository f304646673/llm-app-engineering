import json
from dataclasses import dataclass
from typing import Dict, List, Union

from app.output import SupportResponse
from app.tools import ToolCallRequest, parse_model_action


class PlanningProtocolError(ValueError):
    """表示模型返回的计划动作不符合约定。"""


@dataclass(frozen=True)
class PlanStep:
    """保存计划步骤的说明、工具名称和参数。"""

    description: str
    tool: str
    arguments: Dict[str, object]


@dataclass(frozen=True)
class PlanProposal:
    """保存 Agent 当前目标及按执行顺序排列的步骤。"""

    goal: str
    steps: List[PlanStep]


PlanningAction = Union[PlanProposal, SupportResponse]


def parse_planning_action(raw_response: str) -> PlanningAction:
    """解析严格的计划动作或既有结构化最终答复。

    Args:
        raw_response: 模型返回的 JSON 文本。

    Returns:
        通过校验的计划提议或客服最终答复。

    Raises:
        PlanningProtocolError: 计划结构无效或动作类型不受支持时抛出。
        OutputValidationError: 最终答复不符合 Lesson 02 契约时抛出。
    """
    if not isinstance(raw_response, str):
        raise PlanningProtocolError("model action must be text")
    try:
        payload = json.loads(raw_response)
    except json.JSONDecodeError:
        action = parse_model_action(raw_response)
        if isinstance(action, ToolCallRequest):
            raise PlanningProtocolError("planning action must be plan or final")
        return action

    if not isinstance(payload, dict) or payload.get("type") != "plan":
        action = parse_model_action(raw_response)
        if isinstance(action, ToolCallRequest):
            raise PlanningProtocolError("planning action must be plan or final")
        return action

    if set(payload) != {"type", "goal", "steps"}:
        raise PlanningProtocolError("plan must contain only type, goal, and steps")
    goal = payload["goal"]
    raw_steps = payload["steps"]
    if not isinstance(goal, str) or not goal.strip():
        raise PlanningProtocolError("plan goal must be a non-empty string")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise PlanningProtocolError("plan must contain at least one step")

    steps = []
    for index, raw_step in enumerate(raw_steps, start=1):
        if not isinstance(raw_step, dict) or set(raw_step) != {
            "description",
            "tool",
            "arguments",
        }:
            raise PlanningProtocolError(
                f"plan step {index} must contain description, tool, and arguments"
            )
        description = raw_step["description"]
        tool = raw_step["tool"]
        arguments = raw_step["arguments"]
        if not isinstance(description, str) or not description.strip():
            raise PlanningProtocolError(
                f"plan step {index} description must be non-empty"
            )
        if not isinstance(tool, str) or not tool.strip():
            raise PlanningProtocolError(f"plan step {index} tool must be non-empty")
        if not isinstance(arguments, dict):
            raise PlanningProtocolError(
                f"plan step {index} arguments must be a JSON object"
            )
        steps.append(
            PlanStep(
                description=description.strip(),
                tool=tool.strip(),
                arguments=arguments,
            )
        )
    return PlanProposal(goal=goal.strip(), steps=steps)