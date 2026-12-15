# Lesson 09 模块增量与接口说明

## 相较 Lesson 08 新增的需求

Lesson 08 能在单次模型往返中执行工具，但无法完成依赖前一步结果的多工具问题。本课将相同工具协议放入一个有决策步数上限的循环。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| `app/session/`、`app/memory/`、`app/retrieval/`、`app/output/` | 从 Lesson 08 复制 | 保留会话、记忆、检索和结构化 final 契约 |
| `app/tools/registry.py` | 增加 `lookup_shipment` | 支持根据订单查询结果继续查询物流 |
| `app/loop/engine.py` | 新增 `AgentLoop` | 循环处理模型决策和工具结果，并限制总决策步数 |
| `main.py` | 从单次 runner 改为 AgentLoop | 输出逐步工具轨迹，只保存最终 summary |
| `tests/test_loop*.py` | 新增 | 覆盖累计上下文、步骤上限、工具顺序和会话历史 |

## 数据契约

模型工具请求仍为 `{"type":"tool_call","name":"...","arguments":{...}}`，可调用订单或物流查询。工具结果作为 role/content 消息追加到累积上下文；最终响应仍是 Lesson 07 的 `SupportResponse(category, summary, sources)`。

工具执行由 `ToolRegistry` 控制；模型只能提供请求，不能执行任意代码。`AgentLoop(max_steps)` 统计模型决策轮，final 也占一步；最后一步若仍要求工具，则不执行并抛出 `ToolLoopError`。最终响应通过既有 parser 后才展示和保存 `summary`；工具中间消息不进入短期 Memory。ModelClient 接口不变。

## 协议边界与局限

本课的动态 Loop 不表达严格的业务状态转移；退款流程的阶段和允许转移由 Lesson 10 的确定性 Workflow 负责。工具使用静态 fixture，无网络副作用。循环上限防止无界调用，但不提供持久化恢复或复杂规划。