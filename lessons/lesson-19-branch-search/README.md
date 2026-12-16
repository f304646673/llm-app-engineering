# Lesson 19：分支搜索、回退与前瞻

## 需求引子

Lesson 05 的规划器按单一路径执行；若首个选择走不通，任务会停在死路。对于有多个可行选择且状态可安全复制的规划环境，Agent 可以有限探索备选计划并在失败后回退。

## 核心原理

```mermaid
flowchart TD
    task["契约：从 depot 到 customer"] --> plan["PlanProposal 提供 express / regional 候选"]
    plan --> try1["尝试 express → closed_road"]
    try1 --> fail["死路：未达到目标条件"]
    fail --> restore["恢复父状态 depot"]
    restore --> try2["尝试 regional → hub"]
    try2 --> next["last_mile → customer"]
    next --> verify{"确定性 goal checker"}
    verify -->|"达到目标且预算内"| success["接受路线"]
    verify -->|"预算耗尽/不满足"| stop["明确失败与尝试轨迹"]
```

搜索只在本地不可变路线图中执行；一次动作消耗一个预算单位，候选路径失败后回到父状态再试。goal checker 以实际终态判断成功，不接受 Agent 自报完成。

## 模块边界

- `app/planning/protocol.py`：选择性承接 Lesson 05 的 `PlanProposal` 和 `PlanStep`。
- `app/planning/branch_search.py`：候选分支、预算、状态恢复和事件轨迹。
- `main.py`：组合任务目标、候选计划与最终路线验收。
- `tests/`：覆盖失败支路回退、恢复状态、成功路线和预算耗尽。

## 运行和测试

本课确定性示例不需要 API Key：

```bash
cd lessons/lesson-19-branch-search
./run.sh
```

离线测试：

```bash
cd lessons/lesson-19-branch-search
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互与预期结果

```text
Task contract: Deliver a parcel from depot to customer without external side effects.; max actions=3
[流程] 候选计划 state=depot actions=['express', 'regional']
[流程] 尝试分支 depot --express--> closed_road，剩余预算=2
[流程] 分支失败，恢复状态 closed_road -> depot
[流程] 尝试分支 depot --regional--> hub，剩余预算=1
[流程] 尝试分支 hub --last_mile--> customer，剩余预算=0
Accepted route: regional -> last_mile
Final state: customer
```

Lesson 05 以模型逐步提出计划；本课保留其显式 `PlanProposal`/`PlanStep` 数据边界，但把候选与终态放入确定性环境，以便清楚验证分支恢复。Lesson 07 的验证契约仅作概念参考；Lesson 17 工具目录不属于依赖。当前状态是纯本地可逆状态，不能推断真实工具副作用可撤销；下一步 Lesson 20 会整理经验库中的旧经验，Lesson 21 则保存当前长任务的精确执行进度。

## 非目标

不进行无界或并行搜索，不调用外部工具，不提供通用任务契约，也不把本地回退机制用于数据库、退款或其他不可逆操作。