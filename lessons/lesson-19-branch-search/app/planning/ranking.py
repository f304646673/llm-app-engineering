import json
from typing import Protocol, Sequence

from app.context import ContextBuilder
from app.console import print_context, print_process
from app.model import ModelClient
from app.planning.protocol import PlanStep


class BranchRankingError(ValueError):
    """表示模型返回的分支顺序不是当前状态的合法候选排列。"""


class BranchRanker(Protocol):
    """定义对当前状态的合法分支进行排序的接口。"""

    def rank(
        self, goal: str, state: str, candidates: Sequence[PlanStep]
    ) -> Sequence[str]:
        """返回候选动作 ID 的优先顺序。

        Args:
            goal: 当前搜索目标。
            state: 当前搜索状态。
            candidates: 环境在当前状态允许的全部动作。

        Returns:
            完整且无重复的候选动作 ID 排列。
        """


def _candidate_ids(candidates: Sequence[PlanStep]) -> list[str]:
    """读取候选步骤中唯一且非空的路线 ID。

    Args:
        candidates: 当前状态的合法候选步骤。

    Returns:
        与候选步骤顺序一致的路线 ID。

    Raises:
        BranchRankingError: 路线 ID 缺失、类型错误或重复时抛出。
    """
    identifiers = []
    for candidate in candidates:
        identifier = candidate.arguments.get("route")
        if not isinstance(identifier, str) or not identifier.strip():
            raise BranchRankingError("candidate route IDs must be non-empty strings")
        identifiers.append(identifier)
    if len(set(identifiers)) != len(identifiers):
        raise BranchRankingError("candidate route IDs must be unique")
    return identifiers


def parse_branch_order(raw_response: str, candidates: Sequence[PlanStep]) -> list[str]:
    """解析并验证模型输出的完整候选路线排序。

    Args:
        raw_response: 模型返回的 JSON 文本。
        candidates: 当前状态允许的所有候选步骤。

    Returns:
        完整且无重复的候选路线 ID 排列。

    Raises:
        BranchRankingError: JSON 结构无效或排序包含缺失、重复、未知 ID。
    """
    expected_ids = _candidate_ids(candidates)
    try:
        payload = json.loads(raw_response)
    except (TypeError, json.JSONDecodeError) as error:
        raise BranchRankingError("branch order must be a JSON object") from error
    if not isinstance(payload, dict) or set(payload) != {"type", "actions"}:
        raise BranchRankingError("branch order must contain only type and actions")
    if payload["type"] != "branch_order":
        raise BranchRankingError("type must be branch_order")
    actions = payload["actions"]
    if not isinstance(actions, list) or not all(
        isinstance(action, str) for action in actions
    ):
        raise BranchRankingError("actions must be an array of route IDs")
    if len(actions) != len(set(actions)):
        raise BranchRankingError("branch order must not contain duplicate route IDs")
    if set(actions) != set(expected_ids):
        raise BranchRankingError("branch order must contain every legal route exactly once")
    return actions


class ModelBranchRanker:
    """使用 LLM 为确定性环境提供的合法分支排序。"""

    def __init__(self, client: ModelClient, context: ContextBuilder):
        """保存模型客户端和构造排序上下文的组件。

        Args:
            client: 已配置的模型客户端。
            context: 负责组合系统指令、背景和动态状态输入的构造器。
        """
        self.client = client
        self.context = context
        self._request_count = 0

    def rank(
        self, goal: str, state: str, candidates: Sequence[PlanStep]
    ) -> list[str]:
        """请求模型排序合法分支，并拒绝模型生成的非法动作。

        Args:
            goal: 当前搜索目标。
            state: 当前搜索状态。
            candidates: 环境在当前状态允许的全部动作。

        Returns:
            完整且无重复的候选动作 ID 排列。
        """
        candidate_ids = _candidate_ids(candidates)
        if len(candidates) < 2:
            return candidate_ids

        action_descriptions = [
            {
                "id": candidate.arguments["route"],
                "description": candidate.description,
                "destination": candidate.arguments.get("destination"),
            }
            for candidate in candidates
        ]
        request = {
            "goal": goal,
            "current_state": state,
            "available_actions": action_descriptions,
        }
        messages = self.context.build_messages(
            json.dumps(request, ensure_ascii=False, sort_keys=True)
        )
        self._request_count += 1
        secret = getattr(getattr(self.client, "settings", None), "api_key", "")
        if not isinstance(secret, str):
            secret = ""
        print_context(self._request_count, messages, secret)
        print_process(
            f"请求 LLM 排序 state={state} candidates={candidate_ids}", secret
        )
        order = parse_branch_order(self.client.complete(messages), candidates)
        print_process(f"LLM 分支优先顺序 state={state} actions={order}", secret)
        return order