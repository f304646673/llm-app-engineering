# Lesson 05 模块增量与接口说明

## 相较 Lesson 04 新增的需求

固定退款流程由 Lesson 14 的状态机决定步骤；开放任务的执行路径未知，需要 Agent 显式提出计划，并根据工具观察修订后续步骤。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| Lesson 04 的 Context、Model、Output、Console 和 Tools | 从唯一代码父课选择性延续 | 提供上下文、模型请求、final 契约、实时日志和白名单工具 |
| `app/planning/protocol.py` | 新增 `PlanProposal`、`PlanStep` 及动作解析器 | 明确模型计划的数据契约并校验字段 |
| `app/planning/engine.py` | 新增 `PlanningAgent` | 每轮执行第一步、传回观察并请求计划修订，包含决策步数上限 |
| `main.py` | 从自由工具动作入口改为单次规划任务入口 | 将计划、工具观察和最终摘要呈现为完整可见流程 |
| `tests/test_planning.py` | 新增并调整入口测试 | 覆盖协议、重规划、步数限制和单次任务集成 |

## 数据契约

模型计划为 JSON：`{"type":"plan","goal":"...","steps":[{"description":"...","tool":"lookup_order","arguments":{"order_id":"ORD-1001"}}]}`。目标和步骤说明必须非空，每个步骤的工具参数必须为对象。Agent 每轮只执行 `steps[0]`，将注册表返回的结构化工具结果加入后续模型请求；模型可依据该观察重新构造计划。最终响应沿用 Lesson 02 的 `category`、`summary`、`sources` 契约。

`PlanningRunResult` 汇总最终响应、所有计划修订、工具执行和模型决策次数。最大决策次数包含计划和最终答复；若最后一次仍返回计划，Agent 不执行该动作，也不声称成功。入口只展示验证通过的最终答复；工具观察仅服务于当前规划过程，不写入跨轮状态。

## 协议边界与局限

模型输出只表达候选计划；`ToolRegistry` 仍验证工具名称和参数。此处计划执行开放任务，不改变 Lesson 14 的固定退款状态机和政策。计划是线性、逐步重规划的，不搜索多个分支；工具结果全部放入当前上下文，长任务预算管理留给 Lesson 06。模型供应商协议仍封装在 `ModelClient`，新增规划模块不依赖具体供应商。