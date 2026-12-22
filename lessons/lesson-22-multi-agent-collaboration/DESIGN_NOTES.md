# Lesson 22 设计说明

## 相较代码起点的增量

唯一代码起点是 Lesson 16。保留 `TaskContractBuilder`/`TaskContract` 的目标、约束、假设、成功条件和订单 ID，并选择性承接其 `Settings`、`ModelClient`、`ContextBuilder`、通用流程日志及工具调用协议。新增 `app/agents/worker.py` 为订单和配送专责 Agent 构造不同的模型上下文；`app/agents/coordinator.py` 将任务分配给它们，验证模型提出的工具调用，再校验 handoff 并安全合并。Lesson 17/18 的工具生态以及 Lesson 21 的 checkpoint 只作为契约参考，不复制源码。

## 数据契约

`Subtask` 固定含 worker、objective 和结构化 `input_data`。`AgentHandoff` 固定含父任务 ID、worker、目标、输入、状态、claims、来源和 issue；`from_payload` 对精确字段集合与基本类型严格验证。completed handoff 至少含一个成功工具来源，非 completed handoff 不得携带 claims。

LLM worker 的唯一输出契约是父课 `ToolCallRequest`：订单 Agent 只允许请求 `lookup_order` 且参数必须等于契约中的 `order_id`；配送 Agent 只允许请求 `lookup_shipment` 且参数必须等于前序 handoff 的真实 `tracking_number`。订单 worker 把 `lookup_order` 的工具结果投影为 `order.*` claims。配送 worker 只读取 `order.tracking_number`，并把它作为 `lookup_shipment` 的参数；缺失时返回 skipped，不调用第二个模型或工具，也不猜测 ID。配送结果投影为 `shipping.*` claims。协调器校验 task ID，一致值按首次出现顺序合并来源，冲突值抛出 `AgentMergeConflict`。

## 模型供应商协议边界

`ModelClient` 从 Lesson 16 选择性承接，负责兼容 Chat Completions 的 HTTP 协议、凭据配置、请求/响应日志及供应商 envelope 解析。worker 的角色提示和 JSON 工具调用与供应商无关；协调器不读取供应商响应格式，只接收已解析并校验的 `ToolCallRequest`。工具执行事实及 handoff claims/sources 来自本地工具结果，不由模型撰写；协调事件按实际发生顺序即时输出。

## 局限与非目标

专责职责由代码固定，不会把任意任务自主拆分；依赖顺序执行，不提供并行调度、网络 handoff、跨进程 checkpoint 或自动冲突裁决。模型可能提出无效请求，严格的工具名/参数校验会在执行前拒绝；工具数据和 schema 仅用于课程演示。
