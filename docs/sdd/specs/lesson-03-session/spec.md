# Lesson 03 规格：Session 隔离与生命周期

状态：已验证

## 问题

Lesson 01–02 处理无状态请求。当客服原型需要同时服务多个用户、且同一用户可以开启多段对话时，应用必须能区分每段会话并独立关闭。Session 生命周期从本课的多用户需求引入，单次请求课程本身不需要它。

## 用户场景

作为应用，我可以为用户创建不同 Session，按 Session ID 查询，并在关闭一个 Session 时不影响其他 Session。

## 目标

- 添加内存版 SessionStore，支持创建、查询、关闭和按用户列出活动会话。
- 将 Lesson 02 的 ContextBuilder 和 ModelClient 调用流程组合进本课入口。
- 在活动 Session 生命周期内执行多次 LLM 对话，允许同一用户同时保留多段 Session。
- 通过 Session ID 选择目标对话，单独关闭一个 Session 不影响其他活动 Session。
- 测试 mock 模型服务，离线验证集成流程，不需要真实 API Key。

## 非目标

- 保存消息历史、基于历史构造 Context、长期 Memory 或进程重启后的持久化。

## 功能要求

- **FR-1：** Session 有唯一 ID、所属用户 ID、创建时间和可选结束时间。
- **FR-2：** 关闭一个 Session 不会关闭同一用户的其他 Session。
- **FR-3：** 拒绝空用户 ID；查询或关闭未知 Session ID 不应导致程序崩溃。
- **FR-4：** 继承通用实时流程日志；每个 Session 请求前展示实际 system/background/user 消息和历史顺序，模型响应返回后立即可见，Session ID 仅用于路由与应用事件。
- **FR-5：** CLI 启动时创建 Session；普通文本发送给当前 Session，`/new`、`/list`、`/use <id>`、`/close` 和 `/quit` 分别支持创建、列出、切换、关闭和退出。
- **FR-6：** 每条普通文本都使用继承的 ContextBuilder 和 ModelClient；Session ID 用于应用侧路由与日志，不作为模型 prompt 内容发送。
- **FR-7：** 关闭当前 Session 不影响其他活动 Session；退出时关闭该用户剩余的活动 Session。
- **FR-8：** 说明本课新增 Session 模块与继承模块的职责边界，以及 Session 不保存消息历史。

## 验收标准

- **AC-1：** 同一用户可以同时拥有两个不同的活动 Session。
- **AC-2：** 关闭会话只会关闭对应 Session，重复关闭不会产生副作用。
- **AC-3：** 测试使用固定时钟，不需要网络或 API Key。
- **AC-4：** CLI 可创建至少两个并行 Session，并通过 `/use <id>` 选择目标 Session 发起前课的模型对话。
- **AC-5：** 关闭其中一个 Session 后，另一个仍活动且可继续发起模型调用。
- **AC-6：** 每条对话都包含 Lesson 02 的 system 指令、背景和 user 消息；Session ID 不出现在模型消息中。
- **AC-7：** `/quit` 或终端中断时关闭该用户剩余的活动 Session。
- **AC-8：** 集成测试 mock 模型服务，验证多 Session 路由、隔离关闭和前课能力复用，不发起网络请求。
- **AC-9：** 设计说明区分 Session 元数据、短期 Memory、Context 构造和模型传输职责，并说明 L03 尚未实现消息历史。

## 通用实时流程日志

- **FR-LOG：** 在继承的 ModelClient 边界输出最终待发上下文和模型文本；TTY 使用统一流程颜色并 flush，非 TTY 无 ANSI，不在退出时回放消息轨迹。
- **AC-LOG：** Session 集成测试验证切换会话后展示并发送的上下文均属于当前会话，且日志先于对应模型调用、不含 API Key。

## 验证方式

- 在本课目录运行 `.venv/bin/python -m unittest discover -s tests -v`。
- 使用 mock Settings/ModelClient 执行多 Session 路由和生命周期集成测试，不发起网络请求。
- 运行 `bash -n run.sh`；真实 CLI 运行需配置本地 API Key。