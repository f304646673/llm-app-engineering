import argparse
import json
import os
import sys

from app.config import ConfigurationError, Settings
from app.context import ContextBuilder
from app.console import configure_logging, print_process
from app.model import ModelAPIError, ModelClient
from app.planning import (
    BranchRankingError,
    BranchSearchAgent,
    ModelBranchRanker,
    RouteEnvironment,
)

TASK = (
    "Deliver a parcel from depot to customer within three actions. "
    "Prefer the express shortcut when choosing among available routes."
)
RANKING_INSTRUCTIONS = (
    "You rank route choices for a bounded branch-search Agent. "
    "Return only a JSON object with exactly type=branch_order and actions, "
    "where actions is a complete ordered list of the provided legal action IDs. "
    "Do not invent, omit, or repeat IDs. Rank by the user's stated preference. "
    "You only choose search order: never claim the task is complete."
)


class DemoBranchRanker:
    """以固定路线偏好提供无需网络的可重复排序器。"""

    def rank(self, goal, state, candidates):
        """将 express 放在前面，其他动作保持环境原顺序。

        Args:
            goal: 当前搜索目标。
            state: 当前搜索状态。
            candidates: 环境在当前状态允许的全部动作。

        Returns:
            完整且无重复的候选路线 ID 排列。
        """
        identifiers = [str(step.arguments["route"]) for step in candidates]
        return sorted(identifiers, key=lambda route: (route != "express", identifiers.index(route)))


def main(argv=None) -> int:
    """执行一次分支排序和有预算的本地路线搜索。

    Args:
        argv: 可选命令行参数；默认读取进程参数。

    Returns:
        找到目标时返回 0，配置或参数错误时返回 2，模型/搜索失败时返回 1。
    """
    parser = argparse.ArgumentParser(description="LLM-ranked bounded branch search")
    parser.add_argument(
        "--demo", action="store_true", help="run a deterministic offline demonstration"
    )
    args = parser.parse_args(argv)
    configure_logging(os.environ.get("LLM_LOG_LEVEL", "INFO").upper())
    print(f"Task: {TASK}; max actions=3")

    if args.demo:
        ranker = DemoBranchRanker()
    else:
        try:
            settings = Settings.from_env()
        except ConfigurationError as error:
            print(f"Configuration error: {error}", file=sys.stderr)
            return 2
        context = ContextBuilder(
            instructions=RANKING_INSTRUCTIONS,
            background=(
                "The environment is a reversible local route graph. "
                "Only listed actions are legal; the application checks the final state."
            ),
        )
        ranker = ModelBranchRanker(ModelClient(settings), context)

    print_process("开始有预算的本地分支搜索")
    try:
        result = BranchSearchAgent().search(
            RouteEnvironment(),
            start="depot",
            goal_state="customer",
            budget=3,
            ranker=ranker,
        )
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except BranchRankingError as error:
        print(f"Invalid branch ranking: {error}", file=sys.stderr)
        return 1

    if not result.success:
        print(
            f"Search failed: budget exhausted; attempted={len(result.events)} branch event(s)"
        )
        return 1

    route_names = [str(step.arguments["route"]) for step in result.path]
    print(f"Accepted route: {' -> '.join(route_names)}")
    print(f"Final state: {result.final_state}")
    print(f"Remaining search budget: {result.remaining_budget}")
    print("Goal verified by local environment: yes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())