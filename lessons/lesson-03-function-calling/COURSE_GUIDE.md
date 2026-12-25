# Lesson 03：让模型请求应用查询业务数据

Lesson 02 已经能把模型返回的 JSON 解析成有字段的数据，但模型仍不知道动态订单状态。要回答“订单到哪了”，应用需要提供可调用的业务能力，并在真正执行前检查模型提出的请求。

本课在 Lesson 02 的结构化答复流程上增加一次应用侧工具往返：模型提出工具名称和参数，程序验证后查询本地订单数据，再把结果交给模型生成最终答复。

## 本课流程

```mermaid
flowchart TD
    input["用户输入订单问题"] --> context["ContextBuilder 组合客服规则、工具说明和问题"]
    context --> model["ModelClient 请求模型"]
    model --> action{"返回工具请求还是最终答复？"}
    action -->|工具请求| parse["解析工具名称和参数"]
    parse --> validate["ToolRegistry 检查白名单和参数"]
    validate --> execute["查询本地订单 fixture"]
    execute --> append["追加模型请求和工具结果"]
    append --> followup["再次请求模型"]
    action -->|最终答复| response["解析并校验 SupportResponse"]
    followup --> response
    response --> display["展示分类、摘要和来源"]
```

程序最多执行一次工具。模型也可以不调用工具而直接返回最终答复；若请求工具，程序验证请求并执行白名单中的 `lookup_order`，然后再发一次模型请求。

## 核心数据结构

运行 `./run.sh` 后，在 `You:` 提示中输入一个需要查询订单的问题：

```text
Where is order ORD-1001?
```

`ContextBuilder` 将程序预设的客服规则、工具说明和用户输入组装成消息。下例省略了与结构无关的规则正文：

```python
[
    # 程序预设：客服规则、JSON 输出约定、支持时间和已注册工具说明
    {"role": "system", "content": "...instructions... Background: ...lookup_order(order_id: string)..."},
    # 用户自定义输入：在 You: 提示后输入的问题
    {"role": "user", "content": "Where is order ORD-1001?"},
]
```

本课的工具协议是放在 `message.content` 中的 JSON 文本，不是模型供应商原生的 `tool_calls` 字段。模型提出的请求形如：

```json
{
    "type": "tool_call",
    "name": "lookup_order",
    "arguments": {"order_id": "ORD-1001"}
}
```

ModelClient 将这段文本从 Chat Completions 响应的 `choices[0].message.content` 中取出。HTTP 返回体的外层结构如下；其中 `content` 是上述 JSON 文本：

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
                "content": "{\"type\":\"tool_call\",\"name\":\"lookup_order\",\"arguments\":{\"order_id\":\"ORD-1001\"}}"
            },
            "finish_reason": "stop"
        }
    ],
    "usage": {"prompt_tokens": 150, "completion_tokens": 30, "total_tokens": 180}
}
```

请求中的 `system` 是程序提供的规则和工具说明，`user` 是用户输入；返回中的 `assistant` 表示模型生成的内容。消息的 `role` 标记消息来源，所以请求和返回的角色不同是正常的。本示例 `finish_reason` 为 `stop`，表示模型正常结束回答；其他常见取值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)。不同兼容服务支持的取值可能略有差异。

工具成功后，程序把模型的原始工具请求和工具结果追加到下一次请求。这里工具结果使用 `user` 消息承载，是本课应用侧协议的实现方式，并非供应商统一规定的工具消息格式：

```python
[
    # 程序预设：原始 system 规则与工具说明
    {"role": "system", "content": "...客服规则和工具说明..."},
    # 用户自定义输入：原始问题
    {"role": "user", "content": "Where is order ORD-1001?"},
    # 模型生成：已解析的工具请求原文
    {"role": "assistant", "content": "{\"type\":\"tool_call\",...}"},
    # 程序生成：白名单工具查得的订单结果
    {"role": "user", "content": "Tool result for lookup_order: {\"found\": true, ...}"},
]
```

订单 `ORD-1001` 的本地 fixture 包含状态 `shipped`、物流单号 `TRK-1001` 和预计送达日期。工具输出不会自动成为最终答复；模型还要根据它返回 `category`、`summary`、`sources`，随后由 Lesson 02 的解析器校验并转换为 `SupportResponse`。

## 关键代码

先看按调用顺序拼接的代码骨架，再看对应流程图。骨架中的 `...` 明确表示省略初始化、日志等非核心实现；代码来自多个文件，不能作为单个程序直接运行。

```python
# main.py：组装上下文并进入工具往返
...
response, _ = complete_with_one_tool(
    ModelClient(settings),
    context_builder.build_messages(user_input),
    tool_registry,
)
...

# app/tools/runner.py：控制第一次请求、工具执行和第二次请求
def complete_with_one_tool(
    client: ModelClient,
    messages: Sequence[Mapping[str, str]],
    registry: ToolRegistry,
) -> Tuple[SupportResponse, List[ToolExecution]]:
    raw_action = client.complete(messages)
    action = parse_model_action(raw_action)
    if isinstance(action, SupportResponse):
        return action, []
    ...
    result = registry.execute(action.name, action.arguments)
    follow_up_messages = [dict(message) for message in messages]
    follow_up_messages.extend([
        {"role": "assistant", "content": raw_action},
        {"role": "user", "content": (
            f"Tool result for {action.name}: "
            f"{json.dumps(result, ensure_ascii=False, sort_keys=True)}"
        )},
    ])
    ...
    final_action = parse_model_action(client.complete(follow_up_messages))
    if isinstance(final_action, ToolCallRequest):
        raise ToolProtocolError("only one tool call is allowed per user turn")
    return final_action, [ToolExecution(name=action.name, result=result)]

# app/tools/protocol.py：只解析动作，不执行工具
def parse_model_action(raw_response: str) -> Union[ToolCallRequest, SupportResponse]:
    ...
    if action_type == "tool_call":
        ...  # 检查字段集合、工具名和 arguments 类型
        return ToolCallRequest(name=name.strip(), arguments=arguments)
    ...
    if action_type == "final":
        ...  # 检查 final 字段后交给 Lesson 02 的 parse_response()
        return parse_response(...)
    ...

# app/tools/registry.py：校验参数后执行本地白名单工具
def execute(self, name: str, arguments: Dict[str, object]) -> Dict[str, object]:
    if name != "lookup_order":
        raise ToolExecutionError("unknown tool")
    if not isinstance(arguments, dict) or set(arguments) != {"order_id"}:
        raise ToolExecutionError("lookup_order requires only order_id")
    order_id = arguments["order_id"]
    if not isinstance(order_id, str) or not re.fullmatch(r"ORD-[0-9]{4}", order_id):
        raise ToolExecutionError("order_id must match ORD-1234")
    ...  # 查询本地 fixture，并处理订单不存在的情况
    return result
```

以下流程图把骨架中的函数调用和分支对应到运行时节点：

```mermaid
flowchart TD
    input["ContextBuilder 组装消息"] --> request["ModelClient 第一次请求"]
    request --> parse["parse_model_action 解析 JSON"]
    parse --> action{"工具请求还是最终答复？"}
    action -->|最终答复| final_check["Lesson 02 parser 校验字段和类型"]
    final_check --> result["返回 SupportResponse"]
    action -->|工具请求| protocol["检查动作类型、字段和参数对象"]
    protocol --> registry["ToolRegistry 校验工具白名单和业务参数"]
    registry --> execute["执行本地 lookup_order"]
    execute --> append["追加 assistant 工具请求和 user 工具结果"]
    append --> request2["ModelClient 第二次请求"]
    request2 --> parse2["再次解析模型响应"]
    parse2 --> repeated{"再次请求工具？"}
    repeated -->|是| reject["抛出 ToolProtocolError"]
    repeated -->|否| final_check
```

**1. 入口组装：** [main.py](main.py) 读取用户问题，用 `ContextBuilder` 生成消息，再把模型客户端和工具注册表交给 `complete_with_one_tool()`。成功返回后，入口展示已校验的响应字段。

```python
response, _ = complete_with_one_tool(
    ModelClient(settings),
    context_builder.build_messages(user_input),
    tool_registry,
)
print(f"Category: {response.category}")
print(f"Summary: {response.summary}")
print(f"Sources: {', '.join(response.sources) if response.sources else 'None'}")
```

**2. 单次工具往返：** [runner.py](app/tools/runner.py) 是流程控制中心。它先请求模型并解析动作；如果模型直接给出最终响应，就立即返回。若返回工具请求，则调用注册表、构造带工具结果的新消息，再发起第二次请求：

```python
def complete_with_one_tool(client, messages, registry):
    raw_action = client.complete(messages)
    action = parse_model_action(raw_action)
    if isinstance(action, SupportResponse):
        return action, []

    result = registry.execute(action.name, action.arguments)
    follow_up_messages = [dict(message) for message in messages]
    follow_up_messages.extend([
        {"role": "assistant", "content": raw_action},
        {"role": "user", "content": (
            f"Tool result for {action.name}: "
            f"{json.dumps(result, ensure_ascii=False, sort_keys=True)}"
        )},
    ])

    final_action = parse_model_action(client.complete(follow_up_messages))
    if isinstance(final_action, ToolCallRequest):
        raise ToolProtocolError("only one tool call is allowed per user turn")
    return final_action, [ToolExecution(name=action.name, result=result)]
```

这一框架与流程图逐项对应：第一次 `complete()` 后解析动作；工具执行结果被序列化为 `user` 消息；第二次 `complete()` 后再次解析；若模型再次请求工具，就报错而不是执行第二次。`assistant` 保存模型提出的请求，`user` 承载应用执行后的结果，这是本课自定义文本协议的消息约定。

**3. 解析动作协议：** [protocol.py](app/tools/protocol.py) 将 JSON 文本分成 `ToolCallRequest` 或 `SupportResponse`。解析到工具请求时，只检查动作类型、字段集合和参数对象；最终答复则交给 Lesson 02 的 `parse_response()` 做字段与类型校验。

```python
payload = json.loads(raw_response)
action_type = payload.get("type")

if action_type == "tool_call":
    if set(payload) != {"type", "name", "arguments"}:
        raise ToolProtocolError("tool call must contain type, name, and arguments")
    if not isinstance(payload["arguments"], dict):
        raise ToolProtocolError("tool arguments must be a JSON object")
    return ToolCallRequest(name=payload["name"].strip(), arguments=payload["arguments"])

if action_type == "final":
    # 检查 final 字段后，转换为 Lesson 02 的 SupportResponse
    return parse_response(...)
...
```

解析器不是执行器：有效的 `tool_call` 仍需经过下一步注册表校验。无效 JSON 或动作字段不符合协议时会报错；程序不会尝试执行无法识别的内容。

**4. 白名单校验与本地执行：** [registry.py](app/tools/registry.py) 把模型提供的名称和参数当作不可信输入。只有 `lookup_order` 且参数恰好是合法格式的 `order_id` 时，才会查询本地 fixture：

```python
if name != "lookup_order":
    raise ToolExecutionError("unknown tool")
if not isinstance(arguments, dict) or set(arguments) != {"order_id"}:
    raise ToolExecutionError("lookup_order requires only order_id")
order_id = arguments["order_id"]
if not isinstance(order_id, str) or not re.fullmatch(r"ORD-[0-9]{4}", order_id):
    raise ToolExecutionError("order_id must match ORD-1234")

order = self._orders.get(order_id)
result = {"order_id": order_id, "found": False} if order is None else dict(order, found=True)
return result
```

只有在注册表执行成功后，工具结果才会进入后续消息。工具名未知、参数多余或订单号格式错误都会抛出 `ToolExecutionError`，由入口捕获并作为当前请求失败处理。

## 运行结果与边界

可能看到工具调用及 fixture 查询结果，随后看到结构化答复：

```text
[流程] 工具调用开始 name=lookup_order arguments={"order_id": "ORD-1001"}
[流程] 工具执行完成 name=lookup_order result={... "status": "shipped" ...}
Category: shipping
Summary: ...
Sources: ...
```

模型可能直接回答无需订单数据的问题，具体摘要措辞也会变化。稳定的验收点是：工具请求必须通过名称和参数校验，最多执行一次；工具结果进入后续模型上下文；最终答复只有通过结构检查才会展示。订单数据是本地只读 fixture，不是实时业务系统。

## 总结

Lesson 02 让程序能读取模型的结构化答复；Lesson 03 进一步让模型能请求应用提供的业务数据。模型只提出动作，应用负责校验和执行。单次工具往返无法处理依赖多个结果的任务，下一课会引入有界循环。