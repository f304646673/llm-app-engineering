# Lesson 19：分支搜索、回退与前瞻

## 需求引子

Lesson 05 的规划器每轮只执行计划中的第一步，再根据观察重规划；它没有在同一状态保留并比较未选分支的机制。本课让 LLM 为确定性环境提供的合法路线排序，搜索器按预算尝试路线，失败后恢复父状态再试备选项。

## 核心原理

```mermaid
flowchart TD
    task["任务：从 depot 到 customer"] --> candidates["环境列出 express / regional 合法路线"]
    candidates --> context["ContextBuilder 发送目标、状态和路线说明"]
    context --> model["Lesson 05 ModelClient 请求 LLM 排序"]
    model --> validate["校验为完整合法路线 ID 排列"]
    validate --> try1["DFS 按排序尝试首选路线"]
    try1 --> deadend["模拟状态转移"]
    deadend --> fail{"到达 customer？"}
    fail -->|"否"| backtrack["消耗预算并回退父状态"]
    backtrack --> next["按模型顺序尝试下一路线"]
    next --> deliver["继续有界 DFS"]
    deliver --> verify{"本地 goal checker"}
    verify -->|"到达目标且预算内"| success["接受路线"]
    verify -->|"预算耗尽/不满足"| stop["明确失败和尝试轨迹"]
```

LLM 只决定先探索哪条合法分支，不负责产生新动作、执行状态转移或宣告完成。一次路线尝试消耗一个预算单位；搜索器依据实际模拟终态决定回退与成功。

## 模块边界

- `app/planning/protocol.py`：选择性承接 Lesson 05 的 `PlanProposal` 和 `PlanStep`。
- `app/planning/ranking.py`：组合模型上下文、请求分支排序并校验返回的完整合法路线排列。
- `app/planning/branch_search.py`：LLM 排序注入、候选分支、预算、状态恢复和事件轨迹。
- `main.py`：默认调用真实 LLM 排序；`--demo` 使用固定排序器展示相同搜索控制流。
- `tests/`：mock LLM 验证排序改变真实探索次序，并覆盖非法路线、回退、goal checker 和预算耗尽。

## 运行和测试

默认流程使用真实 LLM 为候选路线排序，需要 `.local/.env` 中配置模型参数：

```bash
cd lessons/lesson-19-branch-search
./run.sh
```

运行时会将任务目标、当前状态和环境给出的合法路线说明发给模型。共享配置文件示例（每个变量一行，替换为自己的非提交配置）：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

无密钥的确定性演示和离线测试：

```bash
./run.sh --demo
```

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互与预期结果

在程序的 `Task:` 提示中输入以下任务正文：

```text
Deliver a parcel from depot to customer within three actions. Prefer the express shortcut when choosing among available routes.; max actions=3
```

示例交互日志：

```text
[LLM上下文] ...当前状态 depot 和 express、regional 两个合法动作...
[流程] 请求 LLM 排序 state=depot candidates=['express', 'regional']
[LLM响应] ...{"type":"branch_order","actions":["express","regional"]}...
[流程] 尝试分支 depot --express--> closed_road，剩余预算=2
[流程] 分支失败，恢复状态 closed_road -> depot
[流程] 尝试分支 depot --regional--> hub，剩余预算=1
[流程] 尝试分支 hub --last_mile--> customer，剩余预算=0
Accepted route: regional -> last_mile
Goal verified by local environment: yes
```

若模型把 regional 排在 express 前面，首个尝试就会变为 regional，显示 LLM 排序实际改变搜索过程；模型措辞和排序非确定，稳定验收点是只接受合法 ID 完整排列、搜索严格按其顺序尝试、只有到达 customer 才成功。Lesson 05 每轮执行计划首步并依据观察重规划；本课继承其 ModelClient、ContextBuilder、流程日志和 `PlanStep` 数据边界，但为同一状态保留全部合法选项并用有预算 DFS 回退。Lesson 05 比 Lesson 04 更适合作为唯一父课，因为 04 提供工具循环但没有显式计划步骤契约。结果验证条件由本课应用侧判定；若使用工具目录，Lesson 17 可为搜索提供合法动作候选。当前状态仅为本地可逆模拟，不能推断外部副作用可撤销；后续扩展可把经校验的搜索结果作为 Lesson 20 经验治理的证据。

## 非目标

不进行无界或并行搜索，不让模型生成或执行环境外动作，不接受模型自报成功，不提供通用任务契约，也不把本地回退机制用于数据库、退款或其他不可逆操作。