# 功能规格：lesson-22-multi-agent-collaboration

状态：已验证

## 问题

Lesson 16 能用任务契约清楚声明目标、约束和成功标准，但 Lesson 22 当前 worker 是固定本地函数，普通运行不调用 LLM；因此课程说明的多 Agent 协作没有展示模型参与的专责决策，也没有可供学习者执行的 LLM 使用命令。

## 用户场景

作为协调器，我需要把物流查询任务拆给订单与配送专责 LLM Agent；每个 Agent 在自己的角色上下文中提出受限工具调用，协调器验证调用和结构化 handoff，再按依赖关系传递事实并安全合并结果。

## 目标

- 继承 Lesson 16 的 `TaskContractBuilder`、模型配置/客户端和请求/响应日志边界。
- 将订单查找委派给订单专责 LLM Agent，再将已验证 tracking number 交给配送专责 LLM Agent。
- 每个模型 worker 只能请求协调器为其授权的单个本地工具，工具名和参数须与委派输入精确匹配。
- 每个 worker 返回可校验的结构化 handoff，含 task ID、角色、目标、输入、claims、来源和状态。
- 协调器确定性合并不冲突的 claims 与 sources；相同 claim 键值冲突时明确失败。
- 默认 CLI 使用真实 LLM 展示完整委派和合并；`--demo` 与离线单测无需外部模型服务。

## 非目标

- 不实现自主 Agent、开放式工具执行、跨机器 RPC、并行线程或通用调度平台。
- 不复制 Lesson 17/18 工具生态源码，也不借用 Lesson 21 checkpoint 实现。
- 不通过覆盖冲突或多数投票掩盖相互矛盾的结果。

## 功能要求

- **FR-1：** TaskContract 必须包含可用订单号；缺失信息经澄清后仍无契约时不启动 worker。
- **FR-2：** 每个专责 LLM Agent 接收角色目标、TaskContract、当前 handoff 输入和唯一授权工具，并返回严格结构化的工具调用。
- **FR-3：** 协调器拒绝未授权工具或与委派输入不一致的模型参数；只有通过校验才执行本地工具。
- **FR-4：** 有序委派订单查找，再把订单观察中实际返回的 tracking number 作为配送 LLM Agent 的输入。
- **FR-5：** worker handoff 严格校验字段和状态；claims 与 sources 只能由成功工具执行结果生成。
- **FR-6：** 合并只接受相同 claim 值；冲突值报错并保留可诊断的 claim 键。
- **FR-7：** CLI 默认调用真实 LLM，并展示每个 worker 的模型请求、工具执行、handoff 和最终合并；`--demo` 无凭据运行。
- **FR-8：** README 给出可复制的 LLM 配置步骤、实际启动命令、代表性交互和预期结果。
- **FR-9：** 保留 Lesson 16 数据契约及工具边界，不在运行时导入其他 Lesson 源码。

## 验收标准

- **AC-1：** 给定 ORD-1001，订单 worker 返回 tracking number；配送 worker 使用该值，最终 merged result 显示两个来源和配送状态。
- **AC-2：** 两个独立 mock LLM worker 分别生成正确的 `lookup_order` 和 `lookup_shipment` 请求；配送请求使用第一个工具结果的 tracking number。
- **AC-3：** 缺失或未找到 tracking number 时配送 worker 不调用模型或工具，并返回 skipped。
- **AC-4：** 模型请求未授权工具、错误参数或 malformed JSON 时不执行工具且明确失败。
- **AC-5：** 两个 handoff 对同一 claim 提供不同值时合并失败，不生成伪成功结果。
- **AC-6：** 不符合 schema 的 handoff、未知状态和 task ID 不一致被明确拒绝。
- **AC-7：** 离线测试 mock 模型与工具；`./run.sh --demo` 无需 API Key，默认 LLM 命令能在缺失配置时于发送请求前明确退出。

## 约束

- Python 标准库优先；离线单测 mock 模型和工具，不需 API Key。
- 扩展课；唯一代码起点为 `LESSONS.md` 选择的 Lesson 16。
- 仅选择性承接 Lesson 16 的 `Settings`、`ModelClient`、`ContextBuilder` 和通用流程日志；Lesson 16 保持唯一代码父课。
- Lesson 17/18 工具接口与 Lesson 21 checkpoint 只能作为概念/数据契约参考，不得复制源码或形成第二代码起点。
- 本课保留父课 task contract 和工具接口；模型调用只提出角色限定的单工具请求，协调器保持参数、数据流、handoff 和合并边界。
- 不讨论或增加权限主题。

## 失败场景

- contract 缺订单号、订单不存在、tracking number 缺失时，后续 worker 不应臆造输入。
- worker 失败或 handoff 验证错误时不做成功合并。
- 冲突 claim 必须抛出明确的 `AgentMergeConflict`。

## 依赖与待确认问题

- 无外部 Python 依赖。专责 Agent 通过兼容 Chat Completions 的 LLM 调用和本地只读工具协作；按依赖顺序执行以保证数据来源可追踪。

## 验证方式

- 在本课环境运行离线 unittest，mock 两次角色化模型调用。
- 使用 `./run.sh --demo` 检查离线委派；使用 `printf 'Find shipping status for ORD-1001\n' | ./run.sh` 检查真实 LLM 命令及代表性交互。
- 检查默认模式缺少配置时不发出网络请求，并验证委派、跳过、冲突拒绝和来源合并。
- 验证 `run.sh` 语法、可执行权限和 Git 忽略规则。
