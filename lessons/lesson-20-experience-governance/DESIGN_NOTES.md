# Lesson 20 设计说明

## 相较代码起点的增量

唯一代码起点是 Lesson 15。保留其经验检索/呈现、final 校验后写入和模型日志边界；新增 `app/memory/governance.py` 维护经验版本与状态。Lesson 07/19 的验证证据只作为契约参考，不复制源码。

## 数据契约

v1 父课记录只有 ID、规范化触发词、工具顺序、来源和 `verified: true`；本课读入时视为 revision 1 的 active 项。首次有实质写入时升级为 v2，增加 `status`、正整数 `revision` 和 `superseded_by`。原始任务、订单号、工具参数、模型摘要和用户事实不进入存储。写入通过同目录临时文件与 `os.replace` 原子完成；严格校验失败时不覆盖文件。

同一经验概念由完全一致的规范化触发词列表界定。相同工具顺序合并来源且按首次出现顺序去重；相冲突时最新验证轨迹成为 active，旧版转为 superseded 并记录 `superseded_by`。显式 obsolete 也会使记录立即退出检索。检索沿用父课阈值，但只筛 active。非活动记录按插入顺序限量保留，默认最多 50 条。

## 验证边界

只有 `PlanningAgent.run()` 返回结果才会进入治理路径；该方法仅在 `FinalResponseChecker` 接受 final 来源后返回。因此状态转换输入来自成功工具轨迹与已接受来源。`--demo-governance` 用临时文件演示行为，不依赖模型服务，也不改写共享数据。

## 模型供应商协议边界

治理模块只依赖内部触发词、工具名称和来源名称，不接触供应商 HTTP 请求、响应 envelope 或认证信息。active 经验仍以父课内部 `Experience` 视图传给既有 context builder；模型请求/响应过程日志沿用 Lesson 15 边界。

## 局限与非目标

完全匹配触发词的概念键可能把相近任务拆开；latest verified wins 假定最近证据优先，真实业务可能需要人工仲裁。没有自动时间衰减，obsolete 由调用方显式标记。跨进程并发写锁、Session、用户事实和当前任务 checkpoint 均不属于本模块，后者由 Lesson 21 引入。