# Lesson 01 模块增量与接口说明

## 相较 Lesson 00 新增的需求

Lesson 00 能发送用户文本，但模型不知道应用角色、业务规则和任务背景。客服回答需要固定指令和背景，同时仍要把模型传输细节留在模型客户端中。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| `app/config.py` | 从 Lesson 00 复制 | 继续集中读取、校验模型服务配置 |
| `app/model/` | 从 Lesson 00 复制，调用接口不变 | 继续负责 Chat Completions HTTP 传输和文本响应归一化 |
| `app/context/builder.py` | 本课新增 `ContextBuilder` | 将静态应用指令、可选背景和本轮用户输入组织为模型消息 |
| `main.py` | 调整为先构造 Context 再调用模型 | 连接 ContextBuilder 与 ModelClient，展示本课新数据流 |
| `tests/test_context.py` | 本课新增 | 验证角色、内容组合、空背景省略和空输入校验 |

## 新增模块的输入与输出

`ContextBuilder` 接收必需的 `instructions` 和可选 `background`。调用 `build_messages(user_input)` 后，返回与 Lesson 00 客户端契约相同的 role/content 列表：

```python
[
    {"role": "system", "content": "应用指令\n\nBackground:\n业务背景"},
    {"role": "user", "content": "本轮用户输入"},
]
```

应用指令和背景合并到 system 消息，当前用户输入独立保留为 user 消息。空指令或空用户输入会抛出 `ValueError`，空背景则省略。

主程序的客服示例指令要求模型用中文回复且每次超过 100 个汉字。Lesson 00 没有 system 指令，因此两课针对同一问题可以观察到应用上下文对输出的影响。该长度条件只是发送给模型的自然语言要求；模型可能不完全遵循，本课没有对回复做字符计数或拒绝短回复。

## 与模型接口的关系

ContextBuilder 不发送 HTTP 请求，也不需要知道模型厂商。它只构造应用内部的消息列表，然后交给 Lesson 00 的 `ModelClient.complete(messages)`。客户端再把列表转为本课支持的 OpenAI-compatible Chat Completions 请求，并将外部 `choices[0].message.content` 归一为字符串。

所以这里的“统一”指**本应用模块之间使用稳定的 role/content 消息接口**，不是所有模型服务都遵守同一种外部协议。替换为其他协议的模型服务时，ContextBuilder 不应改变；应由新的客户端适配器转换请求并归一响应。

## 数据流

```text
应用指令 + 可选背景 + 用户输入
                 -> ContextBuilder
                 -> [{role, content}, ...]
                 -> ModelClient
                 -> OpenAI-compatible Chat Completions
                 -> str 回答
```

## 本课边界

ContextBuilder 只组装单次请求，不存储消息、用户身份或多轮状态。ModelClient 仍不理解 Context 的来源。下一课出现多用户、多段对话需求时，才引入 Session 的身份和生命周期；Session 与消息历史仍是不同职责。
