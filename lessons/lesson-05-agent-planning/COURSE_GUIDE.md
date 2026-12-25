# Lesson 05：让 Agent 显式规划并动态重规划

Lesson 04 已能循环调用工具，但每轮只是返回下一动作，不要求模型显式说明目标和计划。对于路径未知的开放任务，显式计划能让下一步可检查，并让新观察有机会改变后续步骤。本课不把固定业务流程当作开放式规划。

## 本课流程

```mermaid
flowchart TD
    task["用户输入开放任务"] --> context["组合任务、规划规则和工具说明"]
    context --> model["请求模型提出目标与有序计划"]
    model --> parse["校验计划字段与步骤"]
    parse --> done{"模型返回 final？"}
    done -->|否：计划| first["应用只执行计划第一步"]
    first --> observe["取得结构化工具观察"]
    observe --> append["将计划和观察加入上下文"]
    append --> model
    done -->|是| output["校验结构化答复并展示"]
```

模型提出的计划是可检查的候选行动，不是应用直接执行的脚本。`PlanningAgent` 每轮只执行 `steps[0]`，收到工具结果后重新请求模型；模型可以保留或修改计划。最多进行六次模型决策，最终答复也计入上限。

## 核心数据结构

启动 `./run.sh` 后，在 `Task:` 提示中输入：

```text
Track ORD-1001 and report its current shipping status.
```

第一轮请求由程序指令、注册工具描述和用户任务组成：

```python
[
    # 程序预设：计划 JSON 契约、逐步执行规则和工具描述
    {"role": "system", "content": "...instructions... Available tools: lookup_order, lookup_shipment..."},
    # 用户自定义输入：在 Task: 提示后输入的目标
    {"role": "user", "content": "Track ORD-1001 and report its current shipping status."},
]
```

计划响应要求 `type`、`goal` 和 `steps`；每个步骤包含 `description`、`tool` 和对象形式的 `arguments`：

```json
{
    "type": "plan",
    "goal": "Track ORD-1001",
    "steps": [
        {
            "description": "Find the order's tracking number",
            "tool": "lookup_order",
            "arguments": {"order_id": "ORD-1001"}
        },
        {
            "description": "Check the shipment status",
            "tool": "lookup_shipment",
            "arguments": {"tracking_number": "TRK-1001"}
        }
    ]
}
```

应用只执行第一步。工具结果作为新消息加入下一轮上下文，形式类似：

```python
[
    # 模型生成：上一轮的计划 JSON
    {"role": "assistant", "content": "{\"type\":\"plan\",...}"},
    # 程序生成：工具返回的实际观察，作为下一轮 user 消息
    {"role": "user", "content": "Tool result for lookup_order: {\"tracking_number\":\"TRK-1001\",...}"},
]
```

模型最终返回 `type=final` 以及 `category`、`summary`、`sources`。ModelClient 从 Chat Completions 返回体的 `choices[0].message.content` 提取这段 JSON 文本；响应外层示例：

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
                "content": "{\"type\":\"final\",\"category\":\"shipping\",\"summary\":\"订单 ORD-1001 正在运输中。\",\"sources\":[\"lookup_order\",\"lookup_shipment\"]}"
            },
            "finish_reason": "stop"
        }
    ],
    "usage": {"prompt_tokens": 220, "completion_tokens": 50, "total_tokens": 270}
}
```

请求消息 `system` 表示程序预设规则，`user` 表示用户任务或应用追加的工具观察；返回消息 `assistant` 表示模型生成内容。示例 `finish_reason=stop` 表示本次生成正常结束；它不说明 Agent 整项任务成功，应用仍要解析并校验结果。常见取值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)，不同兼容服务可能略有差异。

## 关键代码

下面的代码框架按入口、计划解析和 Agent 执行顺序摘自本课源码。`...` 表示省略日志和非核心校验细节；代码来自不同文件，重点是看清计划如何变成一次受控工具执行。

```python
# main.py：构造规划 Agent 并启动任务
...
planning_agent = PlanningAgent(max_steps=6)
result = planning_agent.run(
    ModelClient(settings),
    context_builder.build_messages(task),
    tool_registry,
)
...

# app/planning/protocol.py：将 JSON 计划转换为 PlanProposal
def parse_planning_action(raw_response: str) -> PlanningAction:
    ...
    if not isinstance(payload, dict) or payload.get("type") != "plan":
        ...  # final 委托给既有动作解析器；不接受 tool_call
        return action

    if set(payload) != {"type", "goal", "steps"}:
        raise PlanningProtocolError(...)
    ...
    for index, raw_step in enumerate(raw_steps, start=1):
        if not isinstance(raw_step, dict) or set(raw_step) != {
            "description", "tool", "arguments"
        }:
            raise PlanningProtocolError(...)
        ...  # 校验字段类型并创建 PlanStep
    return PlanProposal(goal=goal.strip(), steps=steps)

# app/planning/engine.py：每轮只执行计划中的第一步
def run(self, client, messages, registry) -> PlanningRunResult:
    current_messages = [dict(message) for message in messages]
    plans = []
    executions = []
    for model_step in range(1, self.max_steps + 1):
        raw_action = client.complete(current_messages)
        action = parse_planning_action(raw_action)
        if isinstance(action, SupportResponse):
            return PlanningRunResult(action, plans, executions, model_step)
        if model_step == self.max_steps:
            raise PlanningLoopError(...)

        plans.append(action)
        next_step = action.steps[0]
        result = registry.execute(next_step.tool, next_step.arguments)
        executions.append(ToolExecution(name=next_step.tool, result=result))
        tool_message = (...)
        current_messages.extend([
            {"role": "assistant", "content": raw_action},
            {"role": "user", "content": tool_message},
        ])
    ...
```

```mermaid
flowchart TD
    input["main.py：组装任务和工具说明"] --> request["PlanningAgent 请求模型"]
    request --> parse["parse_planning_action 校验计划或 final"]
    parse --> action{"模型返回什么？"}
    action -->|final| output["校验并返回 SupportResponse"]
    action -->|计划| limit{"是否还有模型决策次数？"}
    limit -->|没有| stop["抛出 PlanningLoopError"]
    limit -->|有| first["读取 steps[0]"]
    first --> execute["ToolRegistry 校验并执行该工具"]
    execute --> observe["生成结构化工具观察"]
    observe --> append["追加原计划和工具观察"]
    append --> request
```

**计划协议：** [protocol.py](app/planning/protocol.py) 检查模型给出的 `goal` 和 `steps`，并要求每一步都包含 `description`、`tool` 和对象形式的 `arguments`。它将有效计划转换为 `PlanProposal`；final 则沿用既有结构化响应解析。计划是经校验的数据，不是可直接执行的脚本。

**逐步执行：** [engine.py](app/planning/engine.py) 每轮只读取 `action.steps[0]`，将它交给 `ToolRegistry` 校验并执行。成功结果被格式化为工具观察，与模型原始计划一起追加到消息；下一次请求因此能依据真实观察重新规划，而不是预先执行整份计划。

**边界与结果：** `PlanningAgent(max_steps=6)` 将最终答复也计入模型决策次数。若最后一次响应仍是计划，程序在执行计划步骤前抛出 `PlanningLoopError`。最终返回 `PlanningRunResult`，包含答复、计划、工具轨迹和决策步数；入口展示校验后的摘要和来源。

## 运行结果与边界

运行时可能看到每轮待发上下文、模型计划、工具调用、工具观察及后续计划，最后显示 `Agent planning steps`、摘要和来源。模型措辞和计划长度会变化；稳定验收点是每轮只执行计划首步、工具观察在下一轮前加入上下文、步骤/参数经过校验、决策次数不超过 6。

本课从 Lesson 04 的有限工具循环演进，新增结构化目标和计划。计划仍是线性的逐步重规划，不搜索多个备选路径；所有轨迹继续进入上下文，长任务会受上下文预算限制，Lesson 06 将处理这一缺口。

## 总结

显式计划使 Agent 的目标和下一步行动可以检查；逐步执行让工具观察能够改变后续计划。计划不是固定工作流，也不保证模型的自然语言摘要正确，程序仍需校验动作、工具参数和最终结构。