# Lesson 10 模块增量与接口说明

## 相较 Lesson 06 新增的需求

Lesson 09 的 AgentLoop 能动态选择工具，但退款需要固定阶段、合法转移和不受模型措辞影响的决定。本课增加确定性退款 Workflow，并只在调查阶段使用 Loop。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| `app/session/`、`app/memory/`、`app/retrieval/`、`app/output/` | 从 Lesson 09 复制 | 保留会话、记忆、检索和结构化 final 契约 |
| `app/tools/registry.py` | 增加送达日期事实 | 为固定退款政策提供本地订单调查数据 |
| `app/workflow/refund.py` | 新增 `RefundStateMachine` 和 `RefundWorkflow` | 强制合法状态转移，并由代码判断退款条件 |
| `main.py` | 新增 `/refund` 命令 | 展示状态链、决定和原因，并将决定摘要存入 Session |
| `tests/test_workflow*.py` | 新增 | 覆盖审批/拒绝分支、非法转移、Loop 限制和 CLI 集成 |

## 数据契约

CLI 请求为 `/refund <order_id> <yes|no>`。状态只能按 `pending -> investigating -> evaluating -> approved|rejected` 转移。investigating 阶段使用 `AgentLoop(max_steps=3)` 请求 `lookup_order`；若模型提前返回 final，则应用通过同一白名单注册表查询指定订单。政策仅读取工具结果中的 `found`、`status`、`delivered_at` 以及用户明确提供的商品使用状态，不把模型摘要作为订单事实。

订单不存在、商品已使用、订单未送达、日期无效或送达超过 30 天均进入 rejected，并返回确定性原因；仅未使用、已送达且在 30 天内的订单进入 approved。若缺少 `lookup_order` 结果、工具错误或 Loop 超限，不生成决定。终态摘要写入当前 Session；工具中间消息不进入 Memory。ModelClient 和 ToolRegistry 协议保持不变。

## 协议边界与局限

本课的 Workflow 是内存状态机，不持久化恢复状态、不执行支付副作用，也不声称示例退款政策适用于真实业务。固定转移不能穷举开放任务的行动路径；Lesson 11 将在独立的 Agent 规划流程中处理动态目标和重规划，不改变本课确定性退款决定。