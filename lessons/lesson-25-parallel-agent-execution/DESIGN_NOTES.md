# Lesson 25 设计笔记

## 起点与范围

唯一直接代码父课：Lesson 23 动态 Agent 编排。父课已有任务图、依赖引用、受限工具和 handoff，执行循环串行。本课的单一新增概念是有界并行 fan-out/fan-in；Lesson 21 checkpoint、Lesson 22 fixed-role worker 等仅为课程谱系背景，不复制其源码。

## 新增模块与职责

- `app/agents/coordinator.py`：从串行任务循环转为 ready-set 批次。每批最多 `max_workers` 个任务，批次完成前不更新依赖索引；随后按计划原序写入 handoff 索引和输出列表。
- `app/agents/planner.py`：登记 `policy_specialist`，其输入为独立的 `policy_code`，不要求其他 Worker 的 claim。
- `app/agents/worker.py`：为新增角色提供受限的模型角色说明，工具提案仍必须匹配协调器授权的唯一工具和输入。
- `app/tools/registry.py`：新增 `lookup_return_policy` 的本地只读数据，供 demo 和离线测试观察独立任务。

## 数据契约

任务图和 handoff schema 沿用 Lesson 23。一个 task 的 `depends_on` 为空或其所有前序 handoff 已完成，才进入 ready set。失败任务仍产生 `failed` handoff；引用它的任务进入 `skipped`。每个批次通过 barrier 后才会解析 `$from_task`。聚合仍由既有归属/冲突校验负责，最终 handoff、claim、source 次序取自计划，而不是 Future 完成时序。

`ThreadPoolExecutor` 的最大工作线程为正整数配置并裁剪到父课四任务上限。共享示例工具为只读字典，避免把并行演示扩大为并发写事务设计。

## 模型协议边界

Manager 和 Worker 继续通过父课 `ModelClient` 访问兼容 Chat Completions 接口。并发只发生于 Worker 调用/本地工具阶段；请求体和完整供应商返回体仍由模型客户端实际发送边界记录，工具事件由注册表与协调器按发生时序输出。日志沿用父课 `app/console.py`，逐条 flush、TTY 专属颜色、非 TTY 纯文本及凭据遮盖均不在本课重复实现。

## 刻意保留的限制

- 单进程、有限任务图、线程池；没有分布式持久队列或取消协议。
- 只读工具避免写冲突；没有锁、事务、补偿或自动重试。
- 批次中一个 Future 抛出协议异常时，协调器传播异常；工具执行错误则转成 handoff 状态。
- 同一批次有失败时，独立任务继续执行，最后状态为 `partial`；依赖后续任务只读取成功 handoff。
