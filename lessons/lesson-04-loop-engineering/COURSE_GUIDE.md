# Lesson 04：用有界循环完成多步工具任务

Lesson 03 允许模型请求一次工具，但“先查订单，再根据物流单号查物流”需要把第一步结果交回模型，让它选择下一步。本课把模型决策和工具执行放入一个有上限的循环。

## 本课流程

```mermaid
flowchart TD
    input["用户输入多步任务"] --> context["准备当前消息与工具说明"]
    context --> request["请求模型决定下一动作"]
    request --> action{"工具请求还是 final？"}
    action -->|工具请求| limit{"是否仍有模型决策步数？"}
    limit -->|有| validate["检查工具名称和参数"]
    validate --> execute["执行白名单工具"]
    execute --> append["追加工具结果到消息"]
    append --> request
    limit -->|已到上限| error["停止并报告循环上限"]
    action -->|final| parse["解析并校验结构化答复"]
    parse --> display["展示客服结果"]
```

`AgentLoop(max_steps=3)` 最多请求模型三次，最终答复也占一次决策。若最后一次仍请求工具，程序不会执行该工具，而是以 `ToolLoopError` 停止。

## 核心数据结构

启动 `./run.sh`，在 `You:` 提示中输入：

```text
Track order ORD-1001 and tell me its shipping status.
```

程序预设规则与用户输入先组成第一轮消息：

```python
[
    # 程序预设：客服规则、工具决策要求、JSON 答复约定和工具说明
    {"role": "system", "content": "...instructions... Available tools: lookup_order, lookup_shipment..."},
    # 用户自定义输入：在 You: 提示后输入的追踪任务
    {"role": "user", "content": "Track order ORD-1001 and tell me its shipping status."},
]
```

模型在某一轮可能返回订单查询请求：

```json
{"type": "tool_call", "name": "lookup_order", "arguments": {"order_id": "ORD-1001"}}
```

应用执行后，将 assistant 的工具请求和包含订单查询结果的 `user` 消息追加到本轮上下文。模型下一轮可以据此请求 `lookup_shipment`，其参数使用订单结果中的 `tracking_number`。这套工具请求仍是本课的文本 JSON 协议，不是供应商原生 Function Calling。每次模型输出仍位于 Chat Completions 返回体的 `choices[0].message.content`：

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
    "usage": {"prompt_tokens": 160, "completion_tokens": 30, "total_tokens": 190}
}
```

请求的 `system`/`user` 分别表示程序规则和用户输入；返回的 `assistant` 表示模型生成的消息。`finish_reason: "stop"` 表示该轮生成正常结束，不表示整个 Agent 任务一定已经完成，因为内容也可能是工具请求。其他取值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)；兼容服务之间可能存在差异。

最后模型返回结构化客服答复，程序解析并校验 `category`、`summary`、`sources`，再显示结果。各轮消息只存在于当前任务，不会保存成跨轮 Session 或 Memory。

## 关键代码

下面的代码框架按实际调用顺序摘自入口和循环引擎。`...` 表示省略非核心的配置、错误处理或日志代码；它们是跨文件阅读框架，不是完整可运行程序。

```python
# main.py：构造循环并运行一条用户请求
...
agent_loop = AgentLoop(max_steps=3)
run_result = agent_loop.run(
    ModelClient(settings),
    context_builder.build_messages(user_input),
    tool_registry,
)
...

# app/loop/engine.py：在决策上限内往返模型与工具
def run(self, client, messages, registry) -> AgentRunResult:
    current_messages = [dict(message) for message in messages]
    executions = []

    for step in range(1, self.max_steps + 1):
        raw_action = client.complete(current_messages)
        action = parse_model_action(raw_action)
        if isinstance(action, SupportResponse):
            return AgentRunResult(action, executions, step)
        if not isinstance(action, ToolCallRequest):
            raise ToolProtocolError("model returned an unsupported action")
        if step == self.max_steps:
            raise ToolLoopError(...)

        result = registry.execute(action.name, action.arguments)
        executions.append(ToolExecution(name=action.name, result=result))
        current_messages.extend([
            {"role": "assistant", "content": raw_action},
            {"role": "user", "content": (
                f"Tool result for {action.name}: "
                f"{json.dumps(result, ensure_ascii=False, sort_keys=True)}"
            )},
        ])
    ...
```

```mermaid
flowchart TD
    input["main.py：构造用户消息和工具注册表"] --> request["AgentLoop 请求模型"]
    request --> parse["解析 tool_call 或 SupportResponse"]
    parse --> action{"动作类型？"}
    action -->|final| output["返回结构化结果并展示"]
    action -->|工具请求| valid["检查工具动作和参数"]
    valid --> limit{"当前步是否已到上限？"}
    limit -->|已到| stop["抛出 ToolLoopError，不执行工具"]
    limit -->|未到| execute["ToolRegistry 执行白名单工具"]
    execute --> append["追加 assistant 请求和 user 工具结果"]
    append --> request
```

入口中的 `AgentLoop(max_steps=3)` 把本课新增的循环上限明确传给引擎。引擎每轮先调用模型并解析动作；返回 `SupportResponse` 就结束，返回工具请求则先确认仍有可用决策步，再执行工具。工具结果与原始模型请求追加到 `current_messages`，因此下一轮可以基于前一轮的真实观察继续决定。

上限检查放在工具执行之前：最后一个决策步如果仍然是工具请求，程序抛出 `ToolLoopError`，而不是执行一个没有机会处理结果的工具。返回的 `AgentRunResult` 记录最终响应、成功工具轨迹和实际模型步数，入口再展示这些结果。

## 运行结果与边界

追踪 `ORD-1001` 时，可能看到 `lookup_order`、`lookup_shipment` 依次被请求，最后显示 `Agent steps` 和摘要。模型也可能采用更短路径或措辞不同；稳定验收点是只执行模型提出且通过校验的动作、观察进入下一轮请求、模型决策次数不超过 3。超过上限后，程序必须失败退出，而不能把未完成任务报告为成功。

Lesson 03 的一次工具往返无法完成依赖前序结果的多步任务；本课用有限循环解决它。循环仍让模型动态选择动作，不能强制固定业务阶段；固定状态转移属于另一类问题，不是本课实现内容。

## 总结

本课在 Lesson 03 的工具协议和白名单执行之上增加有界循环，使模型能基于前一步观察继续行动。循环上限控制决策次数，但不负责为开放任务预先制定可检查的计划；下一课将显式表示目标和步骤，并逐步重规划。