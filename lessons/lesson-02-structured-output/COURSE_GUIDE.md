# Lesson 02：让大模型返回可校验的数据

Lesson 01 已经能把客服规则、业务背景和用户问题一起发给大模型。不过，模型返回的还是一段文字。程序如果要稳定地拿到问题分类、摘要和来源，就**不能只靠猜测文字里哪一段代表什么**。

这一课要做的事情：请大模型按约定返回 JSON，再由程序检查内容和格式是否正确。检查通过后，程序才把分类、摘要和来源展示出来。

## 本课流程
程序把上下文交给模型，再检查返回的 JSON 是否能按约定读取：

```mermaid
flowchart LR
        rules["客服规则 + JSON 格式要求"] --> context["ContextBuilder 组装消息"]
        background["支持时间背景"] --> context
        input["用户输入"] --> context
        context --> client["ModelClient 请求模型"]
        client --> raw["收到 JSON 文本"]
        raw --> parser["parse_response 解析并检查字段"]
        parser --> valid{"字段和类型正确？"}
        valid -->|是| result["生成 SupportResponse"]
        result --> display["展示分类、摘要和来源"]
        valid -->|否| error["报告校验错误并失败退出"]
```

## 核心数据结构

程序运行时，你可以在 `You:` 后输入：

```text
I received the wrong color in my order. What should I do?
```

程序会把客服规则、JSON 格式要求、支持时间背景和这条用户输入组合成消息。每条消息包含 `role` 和 `content`：

```python
[
        # 系统预设：客服规则、JSON 字段要求和固定业务背景
        {
                "role": "system",
                "content": (
                        "You are a helpful customer support assistant. "
                        "Answer clearly and do not invent product facts. "
                        "Each response must be written in Chinese and contain more than 100 Chinese characters. "
                        'Return only a JSON object with exactly these fields: "category" (non-empty string), '
                        '"summary" (non-empty string), and "sources" (array of source ID strings). '
                        "Use an empty sources array when no external source is provided.\n\n"
                        "Background:\nSupport hours are Monday to Friday, 9 AM to 5 PM."
                ),
        },
        # 用户自定义输入：在 You: 提示后输入的问题
        {
                "role": "user",
                "content": "I received the wrong color in my order. What should I do?",
        },
]
```

模型返回的 HTTP 数据中，`choices[0].message.content` 是程序交给解析器的核心内容。它本身是一段 JSON 文本。下面用 `// 核心` 标出模型回答所在的位置；其他响应字段用于描述本次响应或用量，具体值会变化：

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
                "content": "{\"category\":\"support\",\"summary\":\"客户表示自己收到的商品颜色与下单时选择的颜色不一致，并询问遇到这种情况后应该如何处理。目前提供的上下文只说明客服服务时间为周一至周五上午九点到下午五点，没有说明订单核对方式、换货或退款政策，也没有提供客服电话或其他联系渠道，因此回复不能擅自承诺具体处理结果。\",\"sources\":[]}" // 核心：解析器收到的 JSON 文本
            },
            "finish_reason": "stop"
        }
    ],
    "usage": {
        "prompt_tokens": 150,
        "completion_tokens": 45,
        "total_tokens": 195
    }
}
```

请求里的 `system` 表示程序提供的客服规则、JSON 要求和背景，`user` 表示用户输入；返回里的 `assistant` 表示模型生成的内容。这个角色标记的是消息来自哪一方，所以请求与回答的 `role` 不同是正常的。

本示例中的 `finish_reason` 是 `stop`，表示模型正常结束了这次回答。其他常见取值及详细含义见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)；不同兼容服务支持的取值可能略有不同。

解析器再把 `content` 中的 JSON 文本转换成 Python 数据，并检查字段是否恰好为 `category`、`summary`、`sources`。通过检查后得到：

```python
SupportResponse(
        category="support",
        summary="客户表示自己收到的商品颜色与下单时选择的颜色不一致，并询问遇到这种情况后应该如何处理。目前提供的上下文只说明客服服务时间为周一至周五上午九点到下午五点，没有说明订单核对方式、换货或退款政策，也没有提供客服电话或其他联系渠道，因此回复不能擅自承诺具体处理结果。",
        sources=[],
)
```

入口最后展示这些字段：

```text
Category: support
Summary: 客户表示自己收到的商品颜色与下单时选择的颜色不一致，并询问遇到这种情况后应该如何处理。目前提供的上下文只说明客服服务时间为周一至周五上午九点到下午五点，没有说明订单核对方式、换货或退款政策，也没有提供客服电话或其他联系渠道，因此回复不能擅自承诺具体处理结果。
Sources: None
```

这里的内容是示例，模型的具体措辞可能不同；稳定的部分是程序只在 JSON 结构和字段检查通过后，才展示解析结果。system 指令还要求中文摘要超过 100 个汉字，但 parser 只检查摘要非空，不会校验语言或长度，也不能保证摘要事实正确。

## 关键代码

客户端仍返回文本，新增的解析步骤负责把文本变成有明确字段的数据：

```python
raw_response = ModelClient(settings).complete(
        context_builder.build_messages(user_input)
)
response = parse_response(raw_response)
```

解析器检查必需字段和多余字段：

```python
expected_fields = {"category", "summary", "sources"}
if set(payload) != expected_fields:
        missing = sorted(expected_fields - set(payload))
        extra = sorted(set(payload) - expected_fields)
```

字段齐全且类型正确后，解析器才创建 `SupportResponse`。提示大模型返回 JSON 并不能保证它每次都遵守格式；真正把关的是程序收到结果后的检查。

## 总结

本课在模型返回文本后增加了一步解析和检查：大模型按约定给出 JSON，程序确认字段符合要求，再把结果转换成 `SupportResponse` 并展示。这样，后续代码拿到的就不再是一段需要猜意思的自由文本，而是可以按字段读取的数据。