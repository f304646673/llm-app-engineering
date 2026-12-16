# Lesson 06 模块增量与接口说明

## 相较 Lesson 05 新增的需求

Lesson 05 逐步追加计划和工具观察，长任务会不断增大请求。Lesson 06 在不丢失目标和已验证事实的前提下，为 Agent 请求引入明确字符预算。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| Lesson 05 `app/planning/`、Context、Model、Output、Console 和 Tools | 从唯一代码父课选择性延续 | 延续计划、重规划、消息契约、结构化 final 和白名单工具 |
| `app/context/agent_context.py` | 新增 `AgentContextManager`、结果对象和预算错误 | 在预算内保留完整消息，超限时重建结构化任务状态 |
| `app/planning/engine.py` | 每轮模型请求前接入管理器 | 压缩后的目标、计划和观察继续驱动后续行动 |
| `main.py` | 保留预算控制命令，输入改为独立任务 | 使预算变化及压缩行为可观察，不依赖跨轮状态 |
| `tests/test_agent_context.py` | 新增 | 覆盖预算内、压缩、状态保留、超限和规划集成 |

## 数据契约

字符预算只统计 message `content`。未超预算时原样返回消息；超预算时保留 system 指令和当前任务输入，并将 `goal`、`current_plan` 和全部 `verified_observations` 序列化为一个 user 状态消息。规划中的旧动作轨迹不再追加；任务之间不共享历史。若重建后的消息仍超过预算，抛出 `ContextBudgetError`，不调用模型。

`AgentContextResult` 返回消息、压缩标记和前后字符数；`PlanningRunResult` 汇总压缩次数及最近一次决策的字符统计。环境变量默认值为 8192，非正数或非整数在 Agent 初始化时拒绝。

## 协议边界与局限

字符数是稳定、离线可测的课堂近似，不等于模型 token 数。压缩由代码执行，不是 LLM 摘要；只保留当前任务必要状态，不管理跨任务经验或用户事实。模型供应商协议仍封装在 `ModelClient`，上下文策略不依赖具体供应商。