# Lesson 22 设计说明

## 相较代码起点的增量

唯一代码起点是 Lesson 16。保留 `TaskContractBuilder`/`TaskContract` 的目标、约束、假设、成功条件和订单 ID；新增 `app/agents/coordinator.py`，把一个可核对任务分配给订单和配送两个专责 worker。Lesson 17/18 的工具生态以及 Lesson 21 的 checkpoint 只作为契约参考，不复制源码。

## 数据契约

`Subtask` 固定含 worker、objective 和结构化 `input_data`。`AgentHandoff` 固定含父任务 ID、worker、目标、输入、状态、claims、来源和 issue；`from_payload` 对精确字段集合与基本类型严格验证。completed handoff 至少含一个成功工具来源，非 completed handoff 不得携带 claims。

订单 worker 把 `lookup_order` 的结果投影为 `order.*` claims。配送 worker 只读取 `order.tracking_number`，并把它作为 `lookup_shipment` 的参数；缺失时返回 skipped，不猜测 ID。配送结果投影为 `shipping.*` claims。协调器校验 task ID，一致值按首次出现顺序合并来源，冲突值抛出 `AgentMergeConflict`。

## 模型供应商协议边界

本课没有模型调用，不构造 HTTP 请求、模型响应或供应商 envelope。worker 是固定本地函数，通过父课 `ToolRegistry` 执行已注册查询；Coordination 事件由实际执行路径即时打印，不冒充模型日志。

## 局限与非目标

专责职责由代码固定，不会把任意任务自主拆分；依赖顺序执行，不提供并行调度、网络 handoff、跨进程 checkpoint、自动冲突裁决或模型供应商集成。工具数据和 schema 仅用于课程演示。
