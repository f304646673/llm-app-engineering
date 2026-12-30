# Lesson 20 设计说明

## 相较代码起点的增量
唯一代码起点是 Lesson 15，选择性承接其逐步规划、经验检索/呈现、来源门槛、工具接口及 ModelClient 日志边界。父课对同一记录只做去重，不管理历史版本；本课新增确定性治理状态机，让重复证据合并、冲突工具顺序替代旧活动版本，并使退役记录退出检索。

| 模块 | 相较起点的职责与行为差异 |
| --- | --- |
| `app/memory/governance.py` | 新增 `GovernedExperience` 与 `ExperienceGovernance`，实现 active/superseded/obsolete 状态、证据合并、版本替代、显式退役、非活动记录清理及 v1/v2 JSON 处理。 |
| `app/memory/experience.py` | 保留 Lesson 15 的通用触发词提取、相似度参数和经验呈现契约；治理记录转换为父课 `Experience` 视图后供 context 使用，不把治理字段交给规划器。 |
| `app/memory/__init__.py` | 导出治理 API 与存储异常，供入口和测试使用。 |
| `main.py` | 将父课存储替换为治理存储；只检索 active 经验，规划成功且 final 来源门槛通过后调用治理写入，并提供隔离临时文件的 `--demo-governance` 流程。 |

## 数据契约
v1 文件沿用父课顶层 `version`/`experiences` 结构和记录字段；读取时每条 v1 记录视作 `active`、`revision=1`。首次实际写入时整体升级为 v2，每条记录增加 `status`、正整数 `revision` 和 `superseded_by`。两种版本都要求 `verified: true`，且都不保存原始任务、订单号、工具参数、模型摘要或用户事实。v2 写入通过同目录临时文件与 `os.replace` 原子替换；结构或状态非法时明确失败，不覆盖原文件。

同一经验概念由完全一致的规范化触发词列表界定。相同触发词及工具顺序到达时，只合并新的来源名并按首次出现顺序去重；来源没有变化则视为 duplicate。工具顺序冲突时，新验证顺序成为 active，旧活动版本转为 superseded 并记录 `superseded_by`。已存在的旧顺序再次被验证时可以重新激活并增加 revision。`mark_obsolete()` 只接受 active 记录，成功后立即退出检索。检索沿用父课阈值并只返回 active 项；非活动记录按文件插入顺序清理，默认最多保留 50 条。

## 验证边界
只有父课 `PlanningAgent.run()` 正常返回后，入口才调用 `reconcile_verified()`；来源门槛失败、模型/工具失败或没有成功工具轨迹时不会产生治理输入，也不会自动修正。每次状态转换只依据当前成功工具顺序和已接受来源。`--demo-governance` 使用临时目录展示创建、证据合并、冲突替代和 obsolete 过滤，不调用模型、不触碰课程共享经验文件。

## 模型供应商协议边界

治理模块只依赖内部触发词、工具名称和来源名称，不接触供应商 HTTP 请求、响应 envelope 或认证信息。active 经验仍以父课内部 `Experience` 视图传给既有 context builder；模型请求/响应过程日志沿用 Lesson 15 边界。

## 局限与非目标
完全匹配触发词的概念键可能把相近任务拆开；latest verified wins 假定最近证据优先，真实业务可能需要人工仲裁。没有自动时间衰减，obsolete 由调用方显式标记。本模块治理跨任务程序性经验，不保存单次任务的执行进度。