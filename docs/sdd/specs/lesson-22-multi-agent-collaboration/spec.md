# 功能规格：lesson-22-multi-agent-collaboration

状态：已验证

## 问题

Lesson 16 能用任务契约清楚声明目标、约束和成功标准，但复杂任务仍由单一执行者处理。不同专业任务若没有显式委派和结果合并边界，来源、遗漏和互相矛盾的结论都难以检查。

## 用户场景

作为协调器，我需要把物流查询任务拆给订单与配送专责 Agent，以结构化交接共享必要数据，并在汇总前检查冲突，避免把不一致结果直接交给用户。

## 目标

- 继承 Lesson 16 的 `TaskContractBuilder`，仅以其完整契约作为任务入口。
- 将订单查找委派给订单专责，再将已验证 tracking number 交给配送专责。
- 每个 worker 返回可校验的结构化 handoff，含 task ID、角色、目标、输入、claims、来源和状态。
- 协调器确定性合并不冲突的 claims 与 sources；相同 claim 键值冲突时明确失败。
- 本地离线流程展示完整委派和合并，无需外部模型服务。

## 非目标

- 不实现自主 Agent、开放式工具执行、跨机器 RPC、并行线程或通用调度平台。
- 不复制 Lesson 17/18 工具生态源码，也不借用 Lesson 21 checkpoint 实现。
- 不通过覆盖冲突或多数投票掩盖相互矛盾的结果。

## 功能要求

- **FR-1：** TaskContract 必须包含可用订单号；缺失信息经澄清后仍无契约时不启动 worker。
- **FR-2：** 有序委派订单查找，再把订单观察中实际返回的 tracking number 作为配送 worker 的输入。
- **FR-3：** worker handoff 严格校验字段和状态；来源必须来自其成功工具执行。
- **FR-4：** 合并只接受相同 claim 值；冲突值报错并保留可诊断的 claim 键。
- **FR-5：** CLI 展示 contract、worker handoff、合并结果和 sources；无凭据运行。
- **FR-6：** 保留 Lesson 16 数据契约及工具边界，不在运行时导入其他 Lesson 源码。

## 验收标准

- **AC-1：** 给定 ORD-1001，订单 worker 返回 tracking number；配送 worker 使用该值，最终 merged result 显示两个来源和配送状态。
- **AC-2：** 缺失或未找到 tracking number 时配送 worker 不调用工具并返回 skipped。
- **AC-3：** 两个 handoff 对同一 claim 提供不同值时合并失败，不生成伪成功结果。
- **AC-4：** 不符合 schema 的 handoff、未知状态和 task ID 不一致被明确拒绝。
- **AC-5：** 离线测试可运行，普通入口不要求 API Key；继承的父课工具协议测试继续通过。

## 约束

- Python 标准库优先，离线单测，不需 API Key。
- 扩展课；唯一代码起点为 `LESSONS.md` 选择的 Lesson 16。
- Lesson 17/18 工具接口与 Lesson 21 checkpoint 只能作为概念/数据契约参考，不得复制源码或形成第二代码起点。
- 本课保留父课 task contract 和工具接口；只实现狭窄的本地委派协议。
- 不讨论或增加权限主题。

## 失败场景

- contract 缺订单号、订单不存在、tracking number 缺失时，后续 worker 不应臆造输入。
- worker 失败或 handoff 验证错误时不做成功合并。
- 冲突 claim 必须抛出明确的 `AgentMergeConflict`。

## 依赖与待确认问题

- 无外部依赖。专责 Agent 通过本地只读工具协作，按依赖顺序执行以保证确定性。

## 验证方式

- 在本课环境运行离线 unittest。
- 运行代表性交互并检查委派、跳过、冲突拒绝和来源合并行为。
- 验证 `run.sh` 语法、可执行权限和 Git 忽略规则。
