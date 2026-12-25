# Lesson 01：为大模型补充角色、规则和背景

Lesson 00 已经能把用户的一句话交给模型，再把回答显示出来。不过，模型只收到一句孤零零的问题时，并不知道自己扮演什么角色、应该遵守哪些规则，也不了解应用提供的业务背景。客服场景里，这些信息通常不能每次都让用户重复说明。

这一课要做的事情：把应用稳定提供的指令和背景，与用户本轮的问题一起整理好，再交给模型。这里说的 Context，就是模型在当前请求中能看到的这些信息。

## 本课流程
程序先把客服规则、支持时间和用户问题整理成消息，再交给模型：

```mermaid
flowchart LR
    instructions["客服规则"] --> builder["ContextBuilder"]
    background["支持时间背景"] --> builder
    user["用户自定义输入"] --> builder
    builder --> messages["生成 system 与 user 消息"]
    messages --> client["ModelClient 发起网络请求"]
    client --> answer["收到模型回答文本"]
    answer --> display["终端显示 Assistant 答复"]
```

## 核心数据结构

程序运行时，你可以在 `You:` 后输入：

```text
请介绍一下客服支持时间。
```

`ContextBuilder` 会把这条用户输入与程序预先准备的客服规则和支持时间背景组合成下面的消息列表。每条消息是一个普通 Python 字典，包含 `role` 和 `content` 两项：

```python
[
    # 系统预设：客服角色、回答规则和固定业务背景
    {
        "role": "system",
        "content": (
            "You are a helpful customer support assistant. "
            "Answer clearly and do not invent product facts. "
            "Each response must be written in Chinese and contain more than 100 Chinese characters.\n\n"
            "Background:\nSupport hours are Monday to Friday, 9 AM to 5 PM."
        ),
    },
    # 用户自定义输入：在 You: 提示后输入的问题
    {"role": "user", "content": "请介绍一下客服支持时间。"},
]
```

应用规则和业务背景放在 `system` 消息里，用户自己输入的问题放在 `user` 消息里。这样模型收到请求时，既能看到客服回答要求，也能看到支持时间和用户的问题。

模型处理完这组消息后，服务会返回一份 JSON 数据。下面是一个稍完整的示例，字段和值可能因模型服务而不同：

```jsonc
{
    "id": "chatcmpl-example",
    "object": "chat.completion",
    "created": 1700000000,
    "model": "配置的模型名称",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "我们的客服支持时间是周一至周五，上午9点到下午5点。你可以在这个时间段内向客服咨询问题。目前已知的信息只包括客服工作时间，没有提供具体的联系电话或其他联系渠道，所以我不能补充这些细节。如果你有其他问题，也可以继续告诉我，我会根据已知信息为你说明。" // 核心：程序取出的回答文本
            },
            "finish_reason": "stop"
        }
    ],
    "usage": {
        "prompt_tokens": 120,
        "completion_tokens": 112,
        "total_tokens": 232
    }
}
```

这里应用真正关心的核心部分是 `choices[0].message.content`：它是一段回答文本。`ModelClient` 会读取这段文本并交给入口，入口再把它显示在 `Assistant:` 后面。示例回答只是可能的输出，实际措辞以及 token 数量会因模型响应而变化。

请求和返回中的 `role` 表示不同一方：请求里的 `system` 是程序预设的规则与背景，`user` 是用户输入；返回里的 `assistant` 则表示大模型生成的回答。

本示例中的 `finish_reason` 是 `stop`，表示模型正常结束了这次回答。其他常见取值及详细含义见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)；不同兼容服务支持的取值可能略有不同。

## 关键代码

`ContextBuilder` 先保存并清理指令与背景，再为每次用户输入生成消息：

```python
system_parts = [self.instructions]
if self.background:
    system_parts.append(f"Background:\n{self.background}")

return [
    {"role": "system", "content": "\n\n".join(system_parts)},
    {"role": "user", "content": user_input},
]
```

入口只需要把构造结果交给已有客户端：

```python
answer = ModelClient(settings).complete(
    context_builder.build_messages(user_input)
)
```

本课客服指令还要求中文回答超过 100 个汉字。注意，这只是发给模型的提示要求；程序没有数汉字，也不能保证模型一定照做。把“告诉模型要做什么”和“程序检查它是否做到”区分开，是阅读后续课程时很有用的一条线索。

## 总结

本课把程序准备的客服规则、支持时间背景和用户输入整理成 `system` 与 `user` 消息，再交给模型。模型返回完整响应数据后，客户端取出其中的回答文本，交回入口显示。这样，应用既能给模型必要的背景，也能继续沿用简单的文本回答流程。
