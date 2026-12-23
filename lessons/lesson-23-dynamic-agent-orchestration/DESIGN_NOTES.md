# Lesson 23 设计说明

## 唯一代码起点

唯一直接演化父课是 Lesson 22。它最接近本课的问题：已有任务契约、专责 Worker、受限工具提案、handoff 与冲突安全合并，但 `AgentCoordinator.decompose()` 和执行顺序固定。Lesson 16 只通过 Lesson 22 已采用的 `TaskContract` 数据契约延续，不复制 Lesson 16 源码，也不构成第二个代码起点。

## 相较 Lesson 22 的增量

| 模块 | 相较父课的变化 | 解决的问题 |
| --- | --- | --- |
| `app/agents/planner.py` | 新增 `WorkerSpec`/`WorkerCatalog`、`PlannedTask`/`TaskPlan`、严格 parser 和 `LLMTaskPlanner` | 将可委派角色与唯一授权工具显式登记，让 Manager 根据目标产生受限计划 |
| `app/agents/coordinator.py` | 以 `DynamicAgentCoordinator` 替代固定订单/配送分支；保留并扩展 handoff/merge | 校验完整任务图后按依赖执行，运行时解析前序 claims，失败时跳过依赖任务 |
| `AgentHandoff` | 保留父任务 `task_id`，新增计划中的 `subtask_id` | 能把执行结果与动态任务图中的节点稳定关联 |
| `main.py` | 新增 order-only / order-plus-shipping 双场景 demo；默认路径请求 Manager 再请求 Worker | 让任务目标改变时的计划差异与真实 LLM 路径可直接观察 |
| `app/agents/worker.py` | 选择性沿用 Lesson 22 的 worker 实现 | 继续隔离角色上下文，并要求工具名和参数精确匹配协调器授权 |

选择性承接 `config.py`、`console.py`、`context/`、`model/`、`task/`、`tools/`、`output/` 和 `agents/worker.py`。有意不复制 Lesson 22 的 `AgentCoordinator.decompose()`、`_run_order()`、`_run_shipping()`：固定控制流是本课演进对象。没有复制 Lesson 17/18 的工具发现/MCP 或 Lesson 21 的 checkpoint 源码。

## 数据契约

- 父任务仍由 `TaskContract` 表达，包含原始目标、约束、假设、成功条件和订单号。
- Manager 只返回 `{type, goal, tasks}`。每项 task 精确包含 `id`、`worker`、`objective`、`input_data` 和 `depends_on`；总数为 1–4，ID 唯一且依赖只能指向更早的任务。
- `WorkerCatalog` 将 Worker 名、能力描述、唯一工具和输入来源规则绑定。订单 Worker 的 `order_id` 必须等于父契约；配送 Worker 的 `tracking_number` 必须是指向显式依赖订单 handoff 的 `order.tracking_number` 引用。
- 引用使用 `{"$from_task":{"task_id":"order_lookup","claim":"order.tracking_number"}}`。parser 只验证引用结构与计划依赖；Coordinator 只从已完成 handoff 解析值。缺少 handoff 或 claim 时任务 skipped，不回退到模型给出的字面猜测。
- `AgentHandoff` 包含父 `task_id`、图节点 `subtask_id`、Worker、目标、最终输入、状态、工具结果 claims、实际工具 sources 和可选 issue。成功 handoff 必须有 claims 与 sources；失败/跳过 handoff 不携带 claims。
- 聚合器再次校验 handoff schema、父任务归属和子任务 ID 唯一性。相同 claim 值可合并；不同值抛出 `AgentMergeConflict`。Sources 按首次成功执行顺序去重。

## 外部与内部协议

- 外部模型边界只使用父课 `ModelClient.complete(messages) -> str`，兼容 Chat Completions 文本响应。Manager 响应必须是严格 JSON task plan；Worker 响应使用父课 `ToolCallRequest` JSON 协议。
- `LLMTaskPlanner` 负责组装任务契约与轻量 Worker 目录上下文并解析计划；Planner 输出即使来自 mock 或其他实现，也会由 Coordinator 再次校验。
- Worker 只提出单个工具调用，不拥有工具执行权。Coordinator 将提案与 `WorkerSpec.allowed_tool`、已解析输入精确比较，随后才交给 `ToolRegistry` 执行。
- Claims 和 sources 只由注册工具返回值生成；模型输出不直接成为事实。父课 `app/console.py`、ModelClient 和 ToolRegistry 边界负责实时流程日志，不在 `main.py` 重放轨迹。
- `--demo` 使用与默认路径相同的 parser、catalog、coordinator、handoff、merge 和 ToolRegistry；唯一替换的是确定性计划来源与 Worker 提案，以便无密钥复现两个任务图。

## 局限与非目标

任务图最多 4 项，依赖必须以拓扑顺序提供；本课没有并行调度、动态注册 Worker、循环依赖、重试/checkpoint、跨进程持久化、队列或分布式执行。示例能力目录只有订单和配送两个角色，不是通用插件/工具发现系统。当前合并采用命名空间 claims，只有相同键出现不同值时才判定冲突，不提供语义事实对齐或多数投票。