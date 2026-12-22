from dataclasses import dataclass
from typing import Dict, List, Optional

from app.console import print_process
from app.planning.protocol import PlanProposal, PlanStep
from app.planning.ranking import BranchRanker, BranchRankingError


@dataclass(frozen=True)
class BranchEvent:
    """保存一次候选计划的状态转移或回退事件。"""

    kind: str
    source: str
    action: str
    destination: str


@dataclass(frozen=True)
class BranchSearchResult:
    """保存搜索成功路径、全部尝试事件和剩余预算。"""

    success: bool
    path: List[PlanStep]
    events: List[BranchEvent]
    remaining_budget: int
    final_state: str


class RouteEnvironment:
    """提供可逆的本地路线图和确定性合法动作集合。"""

    def __init__(self):
        """初始化含失败捷径和成功替代路线的固定状态图。"""
        self._routes: Dict[str, List[PlanStep]] = {
            "depot": [
                PlanStep(
                    "Try the preferred express shortcut",
                    "move",
                    {"route": "express", "destination": "closed_road"},
                ),
                PlanStep(
                    "Take the regional road",
                    "move",
                    {"route": "regional", "destination": "hub"},
                ),
            ],
            "hub": [
                PlanStep(
                    "Deliver from the hub",
                    "move",
                    {"route": "last_mile", "destination": "customer"},
                )
            ],
            "closed_road": [],
            "customer": [],
        }

    def plan(self, state: str, goal: str) -> PlanProposal:
        """根据当前状态返回一个包含备选动作的显式计划。

        Args:
            state: 当前搜索状态。
            goal: 计划目标说明。

        Returns:
            当前状态可用的候选动作计划。
        """
        return PlanProposal(goal=goal, steps=list(self._routes.get(state, [])))


class BranchSearchAgent:
    """在动作预算内深度优先探索计划分支并回退失败路径。"""

    def search(
        self,
        environment: RouteEnvironment,
        start: str,
        goal_state: str,
        budget: int,
        ranker: BranchRanker,
    ) -> BranchSearchResult:
        """搜索到达目标状态的路线，失败后恢复父状态再试其他计划动作。

        Args:
            environment: 提供候选计划的确定性环境。
            start: 起始状态。
            goal_state: 必须精确到达的成功状态。
            budget: 可执行动作的最大次数。
            ranker: 为当前状态的所有合法候选返回优先顺序的分支排序器。

        Returns:
            包含成功路径、尝试和预算余额的结果。

        Raises:
            ValueError: 状态名称为空或预算不是正整数时抛出。
            BranchRankingError: 排序器返回了非法的候选动作顺序。
        """
        if not start or not goal_state:
            raise ValueError("start and goal_state must not be empty")
        if not isinstance(budget, int) or isinstance(budget, bool) or budget < 1:
            raise ValueError("budget must be a positive integer")
        remaining = budget
        events: List[BranchEvent] = []

        def visit(state: str, path: List[PlanStep]) -> Optional[List[PlanStep]]:
            """递归试探当前状态的候选动作并在回溯时恢复状态。"""
            nonlocal remaining
            if state == goal_state:
                return list(path)
            proposal = environment.plan(state, f"Reach {goal_state}")
            candidate_ids = [str(step.arguments.get("route", "")) for step in proposal.steps]
            ordered_ids = list(ranker.rank(proposal.goal, state, proposal.steps))
            if (
                len(ordered_ids) != len(candidate_ids)
                or len(set(ordered_ids)) != len(ordered_ids)
                or set(ordered_ids) != set(candidate_ids)
            ):
                raise BranchRankingError(
                    "ranker must return every legal route exactly once"
                )
            steps_by_id = dict(zip(candidate_ids, proposal.steps))
            ordered_steps = [steps_by_id[action] for action in ordered_ids]
            print_process(
                f"候选分支 state={state} actions={ordered_ids}"
            )
            for step in ordered_steps:
                if remaining == 0:
                    return None
                remaining -= 1
                destination = str(step.arguments["destination"])
                events.append(BranchEvent("try", state, str(step.arguments["route"]), destination))
                print_process(
                    f"尝试分支 {state} --{step.arguments['route']}--> {destination}，"
                    f"剩余预算={remaining}"
                )
                result = visit(destination, path + [step])
                if result is not None:
                    return result
                events.append(BranchEvent("backtrack", destination, "restore", state))
                print_process(f"分支失败，恢复状态 {destination} -> {state}")
            return None

        path = visit(start, [])
        return BranchSearchResult(
            success=path is not None,
            path=path or [],
            events=events,
            remaining_budget=remaining,
            final_state=goal_state if path is not None else start,
        )