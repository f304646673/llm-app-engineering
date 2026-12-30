# Lesson 21 设计说明

## 相较代码起点的增量

唯一代码起点是 Lesson 06。保留其上下文管理、计划/重规划、白名单工具、ModelClient 和实时流程日志；新增 `app/checkpoint/store.py`，把当前任务的进度从内存变为可恢复文件。Lesson 16 的任务契约可提供 task ID 和目标字段的接口参考；本课 checkpoint 保存当前执行进度，Lesson 20 的经验记忆则复用跨任务的成功做法。

## 数据契约

v1 顶层包含 `task_id`、初始与当前 messages、计划历史、成功工具轨迹、观察、已完成模型步数、`running/completed` 状态和最终响应。task ID 仅允许有限安全字符；加载时严格校验 ID、版本、字段形状、执行与观察数量。completed 状态必须含 final response，running 状态不得含 final response。

每次成功工具观察被追加到下一轮上下文后，规划循环以同目录临时文件和 `os.replace` 原子提交。恢复重建计划与工具执行历史，并从已保存模型步数之后发起下一次模型请求；不再次执行已提交工具。完成 final 后写入 completed，拒绝继续恢复。

## 事务边界与局限

checkpoint 只能保证从最后一次本地提交边界恢复，不能和外部工具的副作用组成事务。如果工具已成功、但进程在 checkpoint 原子替换前终止，重试仍可能重复外部动作；对退款、订单变更等操作还需工具幂等键、交易记录或人工核对。本课不声称跨系统 exactly-once，也不支持并发写同一 task ID。

## 模型供应商协议边界

checkpoint 使用内部 message、`PlanProposal`、`ToolExecution` 和 `SupportResponse` 数据，不解析或保存供应商 HTTP envelope、认证信息或原始网络请求。模型请求/响应 body 和工具事件沿用 Lesson 06 的实际边界与日志模块；checkpoint 事件仅记录 task ID、提交和恢复阶段。

## 验证边界

离线集成测试在一次成功工具调用后触发暂停，用新 PlanningAgent 和 fake client 恢复。断言恢复模型上下文包含持久化观察、计数注册表仍只执行一次工具、final 后状态为 completed，且再次恢复不会发起模型请求。存储测试覆盖损坏文件、ID 不匹配和原子替换失败。
