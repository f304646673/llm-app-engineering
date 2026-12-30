# Lesson 11：用短期 Memory 支持 Session 内追问

Lesson 10 能区分 Session，却只把当前问题发送给模型。用户用代词追问或引用前文时，模型缺少当前会话的上下文。本课从 Lesson 10 选择性延续 Session、ContextBuilder 和 ModelClient，新增按 Session ID 保存近期完整对话轮次的短期 Memory。

## 本课流程

```mermaid
flowchart TD
    input["用户在当前 Session 输入问题"] --> load["读取该 Session 最近 5 轮"]
    load --> context["组合 system、历史消息和本轮问题"]
    context --> model["ModelClient 请求模型"]
    model --> success{"模型回答成功？"}
    success -->|是| show["显示回答"]
    show --> append["追加本轮 user/assistant 消息"]
    append --> next["同一 Session 下一次请求"]
    next --> input
    success -->|否| fail["报告请求失败，不写入不完整轮次"]
```

历史按完整轮次保存，读取时最多取最近 5 轮。写入发生在模型调用成功之后，因此失败请求不会留下只有 user 消息的半轮历史。关闭 Session 或退出程序时，对应历史会清理。

## 核心数据结构

同一 Session 的第二次请求由程序指令、前几轮消息和本轮输入组成。system 来自程序预设；历史中的 user/assistant 消息来自该 Session 已成功完成的对话；最后一条 user 是当前用户输入：

```python
[
    # 程序预设：客服规则和支持时间背景
    {"role": "system", "content": "...instructions... Background: Support hours are Monday to Friday, 9 AM to 5 PM."},
    # 短期 Memory：当前 Session 之前成功完成的用户消息
    {"role": "user", "content": "My order number is 12345."},
    # 短期 Memory：模型此前对该消息的回答
    {"role": "assistant", "content": "我会在本次会话中参考订单号 12345。"},
    # 用户自定义输入：当前追问
    {"role": "user", "content": "What was my order number?"},
]
```

模型返回仍是 Chat Completions 的 `choices[0].message.content` 文本。响应消息的 `assistant` 表示模型生成内容，而请求里的 `system`、历史 `user/assistant` 和当前 `user` 分别表示预设规则、旧轮次来源及本轮输入。示例外层响应：

```jsonc
{
    "id": "chatcmpl-example",
    "object": "chat.completion",
    "model": "配置的模型名称",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "你之前提到的订单号是 12345。"
            },
            "finish_reason": "stop"
        }
    ]
}
```

示例缩短了 `content` 正文以突出响应结构；实际客服指令要求使用中文并超过 100 个汉字。

`finish_reason=stop` 表示这次生成正常结束；应用随后才把本轮 user/assistant 作为完整轮次写入 Memory。常见取值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)；不同兼容服务支持的值可能不同。

## 运行时场景

启动 `./run.sh` 并输入用户 ID，在同一 Session 里先提供一条信息，再追问：

```text
User ID: customer-001
[<session-a>] > My order number is 12345.
Assistant: ...
[<session-a>] > What was my order number?
Assistant: ...
[<session-a>] > /new
[<session-b>] > What was my order number?
Assistant: ...
[<session-b>] > /quit
```

同一 Session 的第二次模型请求会带上第一轮消息；新 Session 的历史为空，模型可能表示没有这段信息。回答受模型生成影响，稳定验收点是请求消息只包含当前 Session 的历史。这样同时观察短期历史对追问的作用和 Session 间的隔离。

## 关键代码

### 短期 Memory 的结构

存储以 Session ID 为键，值是按先后顺序排列的 role/content 消息。`append_turn` 一次追加 user 和 assistant 两条消息；`get_history` 按完整轮次裁取末尾窗口，并返回字典副本：

```python
class ShortTermMemoryStore:
    """按 Session 保存有限轮次的短期对话历史。"""

    def __init__(self, max_turns: int = 5):
        """初始化历史窗口；非正整数配置会触发 ValueError。"""
        if (
            not isinstance(max_turns, int)
            or isinstance(max_turns, bool)
            or max_turns <= 0
        ):
            raise ValueError("max_turns must be a positive integer")
        self.max_turns = max_turns
        self._messages: Dict[str, List[Dict[str, str]]] = {}

    def append_turn(
        self, session_id: str, user_message: str, assistant_message: str
    ) -> None:
        """追加一轮完整对话；空标识或消息会触发 ValueError。"""
        session_id = session_id.strip()
        user_message = user_message.strip()
        assistant_message = assistant_message.strip()
        if not session_id:
            raise ValueError("session_id must not be empty")
        if not user_message or not assistant_message:
            raise ValueError("messages must not be empty")
        self._messages.setdefault(session_id, []).extend(
            [
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": assistant_message},
            ]
        )

    def get_history(self, session_id: str) -> List[Dict[str, str]]:
        """返回最近消息副本；空 Session ID 会触发 ValueError。"""
        session_id = session_id.strip()
        if not session_id:
            raise ValueError("session_id must not be empty")
        messages = self._messages.get(session_id, [])
        recent = messages[-self.max_turns * 2 :]
        return [dict(message) for message in recent]

    def clear(self, session_id: str) -> None:
        """清除指定 Session 的短期历史。"""
        self._messages.pop(session_id, None)
```

实际实现还拒绝空 Session ID 和空消息，并在初始化时确认窗口是正整数且不是布尔值。`max_turns * 2` 是因为每轮由一条 user 与一条 assistant 消息组成；关闭 Session 和程序退出时，入口调用 `clear`。

### 历史如何进入请求

Lesson 10 的活动 Session 检查仍然先发生。选定 Session 后，入口用它的 `session_id` 从 Memory 取历史；ContextBuilder 负责 system 和本轮 user，三部分按“system → 当前 Session 历史 → 当前 user”拼成请求：

```python
base_messages = context_builder.build_messages(command)
# session_id 只用来选择这一段会话的短期历史，不作为模型消息
history = memory.get_history(active_session.session_id)
messages = [
    base_messages[0],
    *history,
    base_messages[1],
]
answer = ModelClient(settings).complete(messages)
print(f"Assistant: {answer}")
memory.append_turn(active_session.session_id, command, answer)
```

Session 本身仍不承载上下文内容，它提供 Memory 查询所需的隔离键。切换 Session 后，`get_history` 返回另一份历史，而固定 system 内容和当前输入仍由 ContextBuilder 构造。模型回答成功后，入口才以同一个 Session ID 保存本轮；若 ModelClient 抛出请求错误，不会执行 `append_turn`，因此不会留下不完整轮次。

## 课程递进与边界

本课唯一代码起点是 Lesson 10，保留 Session 的身份与生命周期、ContextBuilder 和 ModelClient；新增按 Session 隔离的近期历史，并让历史真实进入后续请求。历史只在进程内有效，窗口按轮数限制且不跨 Session。Lesson 12 将处理需要跨 Session 保留的明确用户事实。

## 总结

短期 Memory 回答“当前 Session 最近说过什么”。它让追问可以利用近期对话，同时不把另一段 Session 的消息混入当前请求。
