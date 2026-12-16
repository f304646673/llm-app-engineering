# Lesson 10 模块增量与接口说明

## 相较 Lesson 01 新增的需求

Lesson 01 能为单次请求构造 Context，但应用无法区分多个用户同时进行的不同对话，也没有创建和结束一段对话的生命周期边界。本课只解决会话身份与隔离，不添加聊天历史。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| `app/config.py`、`app/model/` | 从 Lesson 01 复制 | 保留既有配置和模型调用接口；ModelClient 的请求与文本响应契约不变 |
| `app/context/` | 从 Lesson 01 复制 | 保留单次请求的上下文组装能力 |
| `app/session/store.py` | 本课新增 `Session` 与 `SessionStore` | 以 Session ID 区分会话，记录归属、创建时间和结束时间 |
| `main.py` | 将前课对话流程置于交互式多 Session 流程中 | 创建、选择和单独关闭会话；每条用户消息仍经 ContextBuilder 和 ModelClient 处理 |
| `tests/test_session.py` | 本课新增 | 验证创建、查询、同用户会话隔离、关闭和无效 ID，并 mock 测试按 Session ID 路由模型调用 |

## Session 数据结构

`Session` 是不可变的数据对象，包含：

- `session_id`：一段会话的唯一标识。
- `user_id`：会话所属用户。
- `created_at`：创建时间。
- `ended_at`：结束时间；为 `None` 表示仍活动。

`SessionStore` 当前只在内存中保存这些元数据，提供创建、查询、关闭和列出用户活动会话的操作。关闭一个 Session 不会影响同一用户的其他 Session；未知 ID 可安全查询或关闭。

## 与 LLM 请求的关系

本课复制的 `ContextBuilder` 和 `ModelClient` 保持前课接口：ContextBuilder 仍返回 role/content 消息列表，ModelClient 仍面向 OpenAI-compatible Chat Completions，并将响应正文归一成 `str`。SessionStore 不修改或包装这些数据结构。

当前 `main.py` 启动后为用户创建一个 Session，并允许再创建多个 Session。用户通过 `/use <session_id>` 选择某个活动 Session；普通消息在该选择下通过 Lesson 01 的 ContextBuilder 和 ModelClient 发送。`/close` 只结束当前 Session，其他 Session 仍可切换和继续使用；`/quit` 清理剩余活动 Session。真实对话需要 API Key，集成测试通过 mock 离线运行。

这个例子展示的是 Session 的身份、请求路由和独立生命周期：应用知道本次操作属于哪个活动 Session，并可单独结束它。Session ID 不放入发给模型的消息。由于本课没有 Memory，切换 Session 不会恢复过去的用户/助手消息；不同 Session 的模型请求目前共享相同的客服 system 指令和背景，只有本轮 user 输入不同。后续短期 Memory Lesson 才会把历史按 Session 保存并挑选进 Context。

## 数据流与职责边界

```text
user_id -> SessionStore.create() -> Session A, Session B, ...
user_input + chosen Session ID
         -> ContextBuilder.build_messages(user_input)
         -> ModelClient.complete(messages) -> answer
         -> close chosen Session; other Sessions remain active

Session ID 选择并关联本次操作，但不是模型消息的一部分。后续课程：
Session ID -> 对应消息历史 -> ContextBuilder -> ModelClient
```

Session 负责“这段对话属于谁、是否仍活动”；Memory 负责“这段对话中保存了什么”；ContextBuilder 负责“本次请求发送哪些内容”；ModelClient 负责“如何传输请求并归一化模型回答”。
