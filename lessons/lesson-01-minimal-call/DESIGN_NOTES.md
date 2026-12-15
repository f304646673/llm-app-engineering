# Lesson 01 模块增量与接口说明

## 本课解决的问题

应用需要先完成最小闭环：接收一条用户输入，向模型服务发送请求，再把模型回答显示给用户。本课只建立配置、模型传输和命令行入口，不引入对话状态、Context 管理或工具。

## 模块与职责

| 模块 | 本课作用 | 解决的问题 |
| --- | --- | --- |
| `app/config.py` | `Settings` 从环境变量读取模型地址、模型名、API Key 和超时，并校验配置 | 把部署配置与业务代码分开，避免将凭据写进源码 |
| `app/model/client.py` | `ModelClient.complete()` 发送 HTTP 请求、处理响应并返回文本；`ModelAPIError` 统一表示调用失败 | 隔离 HTTP 细节，让入口只关心消息和回答 |
| `app/model/__init__.py` | 导出 `ModelClient` 和 `ModelAPIError` | 提供稳定、简洁的模块导入入口 |
| `main.py` | 读取一条终端输入、调用客户端、显示回答 | 演示最小可运行应用流程 |
| `run.sh` | 加载共享本地环境并以前台启动 Python | 保持配置复用及终端输入输出、退出行为 |

## 请求数据结构是否与模型无关

在应用和 `ModelClient` 之间，消息使用 Python 序列表示，单条消息是含 `role` 和 `content` 的映射：

```python
[
    {"role": "user", "content": "你好"},
]
```

客户端将这组消息与配置的模型名组装成 Chat Completions 请求 JSON：

```json
{
  "model": "配置的模型名",
  "messages": [
    {"role": "user", "content": "你好"}
  ]
}
```

### HTTP 请求字段

本课发送一个非流式 HTTP `POST` 请求到 `{LLM_BASE_URL}/chat/completions`，请求头包括：

- `Authorization: Bearer <API Key>`：认证信息，不放入 JSON，也不会写入日志。
- `Content-Type: application/json`：说明请求体使用 JSON。

当前实际发送的 JSON 字段如下：

| 字段 | 类型 | 本课用途 |
| --- | --- | --- |
| `model` | string | 使用 `LLM_MODEL` 配置的模型标识 |
| `messages` | array | 按顺序提供对话上下文；每项包含 `role` 和 `content` |

Chat Completions 消息的 `role` 用于说明消息来源/用途，常见值包括 `system`、`user`、`assistant`；工具交互还会涉及 `tool` 角色及工具调用字段。`content` 是消息正文。本课只构造一条 `user` 消息；后续 Lesson 会加入 system 指令和更长的消息序列。

该协议还定义了模型服务可支持的其他请求参数，例如采样参数、输出 token 上限、工具定义和流式开关。本课没有发送这些可选参数，也没有开启流式响应。不同模型或兼容服务支持的参数集合可能不同，不能仅凭字段名称相同就假设其行为完全相同。

### 非流式响应结构

典型的 Chat Completions 成功响应是 JSON 对象，结构大致如下（字段和具体值会随模型、请求及服务实现而变化）：

```json
{
  "id": "chatcmpl-example",
  "object": "chat.completion",
  "created": 1700000000,
  "model": "配置的模型名",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "你好，有什么可以帮忙？"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 12,
    "completion_tokens": 8,
    "total_tokens": 20
  }
}
```

常见字段含义：

- `id`：本次生成结果的标识。
- `object`：响应对象类型；非流式 Chat Completions 通常为 `chat.completion`。
- `created`：创建时间的 Unix 时间戳。
- `model`：服务端实际使用或返回的模型标识。
- `choices`：候选结果数组；每项可包含候选序号 `index`、生成消息 `message` 和结束原因 `finish_reason`。
- `usage`：可选的 token 用量统计，通常包含输入、输出和总 token 数。

当启用工具或其他能力时，`message` 还可能包含工具调用等结构，而不只是文本；流式请求则会返回分块事件，响应形态不同于上面的完整 JSON。本课未实现这些分支。

因此，**当前应用内部的消息接口不绑定某个具体模型名称**，调用方只需提供角色和文本；但当前 HTTP 客户端明确实现 OpenAI-compatible Chat Completions 的 `/chat/completions` 端点和字段约定。换用其他协议时，应在客户端内增加适配，或实现另一个满足相同应用接口的客户端；不能假定只更换模型名就能兼容。

## 响应值是否统一

外部响应按 Chat Completions 结构读取 `choices[0].message.content`，并要求它是字符串。具体来说，当前实现取 `choices` 数组的第一项，不处理其他候选项；若数组为空、字段缺失或 `content` 不是字符串，就抛出 `ModelAPIError`。`ModelClient.complete()` 对应用只返回这个 `str`，所以**当前客户端边界上的成功返回值是统一的文本**，错误则转换为 `ModelAPIError`。

这是一种有意的简化和归一化：调用方不需要了解外部 JSON 的嵌套结构，但同时拿不到 token 用量、结束原因、多个候选结果、工具调用或供应商专属元数据。后续若业务需要这些信息，应扩展明确的响应类型，而不是继续假设所有响应都是纯文本。

## 调用流程与可观测性

```text
终端输入 -> role/content 消息 -> ModelClient
          -> Chat Completions JSON -> 模型服务
          <- choices[0].message.content <-
终端显示字符串回答
```

客户端将请求和响应结构写入彩色日志，并遮盖与 API Key 相同的文本；HTTP 认证头不写入日志。完整对话可能包含其他敏感信息，日志仍应按开发/运维数据妥善处理。

## 本课边界

一次进程调用只发送一条用户消息。请求消息列表虽允许多个 role/content 项，但本课入口只创建一个 user 项；客户端不负责构造 Prompt、存储历史或管理会话。这些需求出现时，再在后续 Lesson 增加对应模块。
