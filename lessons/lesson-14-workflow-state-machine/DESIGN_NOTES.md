# Lesson 14 模块增量与接口说明

## 唯一代码起点

唯一直接父课为 Lesson 04：`lessons/lesson-04-loop-engineering`。本课选择性保留有界 AgentLoop、ToolRegistry、ModelClient、结构化响应解析、配置和 console；不从 Session、Memory、RAG 或其他 Lesson 复制源码，也不在运行时导入其他课程。

Lesson 03 的订单工具契约是 Lesson 04 已承接的工具接口，不构成第二个代码起点。

## 模块演进

| 模块 | 演进 | 职责与解决的问题 |
| --- | --- | --- |
| `app/loop/`、`app/tools/` | 选择性延续 Lesson 04 | 在调查阶段执行有界的模型决策和白名单订单查询。 |
| `app/model/`、`app/output/`、`app/console.py` | 选择性延续 Lesson 04 | 保持模型调用、结构化调查响应和实时请求/工具日志契约。 |
| `app/workflow/refund.py` | 新增 `RefundStateMachine`、`RefundWorkflow` | 强制固定阶段顺序，并由代码根据工具事实决定批准或拒绝。 |
| `main.py` | 精简为单次退款任务 | 接收订单号与商品使用状态，显示完整状态轨迹和确定性结果。 |
| `tests/test_workflow*.py` | 新增/调整 | 覆盖合法/非法转移、规则分支、工具回退、Loop 上限及 CLI 结果。 |

## 数据契约

状态只能按 `pending（待处理） -> investigating（调查订单） -> evaluating（按退款规则审核） -> approved（已批准）|rejected（已拒绝）` 转移。英文枚举值保持为稳定的程序契约；日志和 CLI 状态轨迹同时输出中文阶段说明。investigating 阶段使用 `AgentLoop(max_steps=3)` 请求 `lookup_order`；若模型提前返回 final，则应用通过同一白名单注册表查询指定订单。政策仅读取工具结果中的 `found`、`status`、`delivered_at` 以及用户明确提供的商品使用状态，不把模型摘要作为订单事实。

订单不存在、商品已使用、订单未送达、日期无效或送达超过 30 天均进入 rejected，并返回确定性原因；仅未使用、已送达且在 30 天内的订单进入 approved。若缺少对应订单的 `lookup_order` 结果、工具错误或 Loop 超限，不生成决定。结果只返回本次 CLI，不写入跨请求状态。

## 模型供应商协议边界

ModelClient 负责供应商请求与文本响应；AgentLoop 解析工具请求和结构化 final，ToolRegistry 校验参数并返回本地订单 fixture。RefundWorkflow 只消费注册表返回的订单数据，不依赖模型对政策的自然语言判断。

## 局限与非目标

本课的 Workflow 是内存状态机，不持久化恢复状态、不执行支付副作用，也不声称示例退款政策适用于真实业务。固定转移不能穷举开放任务的行动路径；Lesson 05 在另一条独立主线分支处理动态规划，不是本课父课。