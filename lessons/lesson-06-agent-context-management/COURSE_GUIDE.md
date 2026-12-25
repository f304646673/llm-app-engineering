# Lesson 06：在上下文预算内保留 Agent 任务状态

Lesson 05 会不断把计划和工具观察追加到当前请求。任务变长后，完整轨迹可能超过可用上下文；直接截断又可能丢掉目标或已验证事实。本课给消息正文设置字符预算，超限时用程序构造的结构化状态替换旧动作轨迹。

## 本课流程

```mermaid
flowchart TD
    messages["准备当前规划消息"] --> count["统计所有 message content 字符数"]
    budget["读取运行时字符预算"] --> count
    count --> exceeded{"是否超过预算？"}
    exceeded -->|否| keep["保留完整消息轨迹"]
    exceeded -->|是| compact["重建任务状态：目标、最新计划、已验证观察"]
    compact --> recount["重新统计字符数"]
    recount --> fit{"必要状态能否放入预算？"}
    fit -->|能| prepare["将处理后的消息发送给模型"]
    fit -->|不能| fail["报告超限，不请求模型"]
    keep --> prepare
    prepare --> action{"模型返回计划还是 final？"}
    action -->|计划并执行工具| update["更新工具观察并进入下一轮"]
    update --> messages
    action -->|final| result["校验并展示最终答复"]
```

本课压缩是本地的结构化状态重建，不调用 LLM 生成摘要。字符数只统计 `message.content`，是可重复的教学预算近似，并不等于模型 tokenizer 的 token 数。

## 核心数据结构

启动时可设定初始上限，也可在 `Task >` 提示中查询或动态调整：

```text
/context-budget
/context-budget 1535
Track ORD-1001 and report its shipping status.
```

默认预算为 8192 个字符。程序消息包含 system 规则与工具说明、当前用户任务，以及逐步产生的计划和工具观察：

```python
[
    # 程序预设：规划规则、结构化计划要求和工具说明
    {"role": "system", "content": "...instructions... tool descriptions..."},
    # 用户自定义输入：当前 Task > 提示中的任务
    {"role": "user", "content": "Track ORD-1001 and report its shipping status."},
    # 模型生成：此前的计划；执行轨迹增长时可能被压缩替换
    {"role": "assistant", "content": "{\"type\":\"plan\",...}"},
    # 程序生成：此前工具的已验证结果
    {"role": "user", "content": "Tool result for lookup_order: {\"tracking_number\":\"TRK-1001\",...}"},
]
```

当待发消息超过预算，`AgentContextManager` 保留原 system 消息和当前任务输入，并把目标、最新计划及所有已验证观察序列化到新的 user 消息中，舍弃旧的 assistant/tool 轨迹。压缩后的消息形态如下：

```python
[
    # 程序预设：原始 system 指令仍保留
    {"role": "system", "content": "...instructions... tool descriptions..."},
    # 程序生成：由当前任务、最新计划和已验证工具结果构成压缩状态
    {
        "role": "user",
        "content": (
            "Task context:\n[{\"role\": \"user\", \"content\": \"Track ORD-1001...\"}]\n"
            "Compressed execution state:\n"
            "{\"goal\": \"Track ORD-1001...\", \"current_plan\": {...}, "
            "\"verified_observations\": [{\"tool\": \"lookup_order\", \"result\": {...}}]}"
        ),
    },
]
```

这里的摘要式字段由 Python 从已有状态序列化，不是模型写出的自然语言摘要。若必要状态本身仍超过预算，程序抛出 `ContextBudgetError`，不会请求模型，也不会悄悄丢掉这些状态。

每轮模型输出仍由 Chat Completions 的 `choices[0].message.content` 提供。外层响应中的 `message.role` 为 `assistant`，表示内容由模型生成；请求中的 `system` 是程序预设规则，`user` 则可能是用户任务或程序追加的工具观察。`finish_reason=stop` 表示当前生成正常结束，不等于任务已完成。常见值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)；不同兼容服务可能存在差异。

## 关键代码

下面按入口、规划循环和上下文管理器的实际调用顺序展示代码框架。`...` 表示省略交互命令处理、日志和与压缩策略无关的代码；重点是每轮模型请求前都经过 `prepare()`。

```python
# main.py：读取预算并创建 Agent
...
context_budget = int(os.environ.get("AGENT_CONTEXT_MAX_CHARS", "8192"))
planning_agent = PlanningAgent(max_steps=6, context_budget=context_budget)
...
result = planning_agent.run(
    ModelClient(settings),
    context_builder.build_messages(command),
    tool_registry,
)
...

# app/planning/engine.py：在每次模型调用前准备预算内的消息
for model_step in range(1, self.max_steps + 1):
    latest_plan = plans[-1] if plans else None
    context_result = self.context_manager.prepare(
        current_messages,
        task_context,
        latest_plan.goal if latest_plan else goal,
        latest_plan,
        observations,
    )
    ...  # 记录压缩统计并展示实际待发消息
    current_messages = context_result.messages
    raw_action = client.complete(current_messages)
    action = parse_planning_action(raw_action)
    if isinstance(action, SupportResponse):
        return PlanningRunResult(...)
    ...  # 执行计划首步、记录观察并更新 current_messages

# app/context/agent_context.py：未超限时保留原轨迹
def prepare(self, messages, task_context, goal, current_plan, observations):
    copied_messages = [dict(message) for message in messages]
    characters_before = self._character_count(copied_messages)
    if characters_before <= self.max_chars:
        return AgentContextResult(
            copied_messages, False, characters_before, characters_before
        )
    ...
    state = {
        "goal": goal,
        "current_plan": plan_payload,
        "verified_observations": [dict(item) for item in observations],
    }
    ...  # 保留 system 和原任务，将 state 序列化成新的 user 消息
    characters_after = self._character_count(compacted_messages)
    if characters_after > self.max_chars:
        raise ContextBudgetError(...)
    return AgentContextResult(
        compacted_messages, True, characters_before, characters_after
    )
```

```mermaid
flowchart TD
    entry["main.py 读取 AGENT_CONTEXT_MAX_CHARS"] --> loop["PlanningAgent 准备本轮消息"]
    loop --> count["AgentContextManager 统计 content 字符数"]
    count --> within{"是否在预算内？"}
    within -->|是| keep["保留完整消息轨迹"]
    within -->|否| compact["重建目标、最新计划和已验证观察"]
    compact --> recount["重新统计压缩后字符数"]
    recount --> fits{"必要状态能否放入预算？"}
    fits -->|否| fail["抛出 ContextBudgetError，不请求模型"]
    fits -->|是| ready["返回压缩后的消息"]
    keep --> ready
    ready --> request["ModelClient 发送本轮请求"]
    request --> action{"计划还是 final？"}
    action -->|计划并执行工具| update["追加新观察后进入下一决策轮"]
    update --> loop
    action -->|final| result["返回结构化最终答复"]
```

**调用位置：** [engine.py](app/planning/engine.py) 在每轮模型调用前都运行 `context_manager.prepare()`，并将返回的 `context_result.messages` 作为实际请求消息。预算没有超出时保留完整轨迹；超出时才进入压缩分支。

**压缩状态：** [agent_context.py](app/context/agent_context.py) 统计所有消息正文的字符数。触发压缩后，保留 system 指令、原任务输入、目标、最新计划和已验证工具观察，把旧 assistant/tool 往返替换成结构化状态。该状态由 Python 从已有数据序列化，不是模型生成的摘要。

**失败边界：** 压缩后会重新计数；必要状态仍超过预算时抛出 `ContextBudgetError`，所以不会将不完整上下文发送给模型。入口通过 `AGENT_CONTEXT_MAX_CHARS` 设置初始预算，默认 8192；运行时命令可更新后续请求使用的预算。

## 运行结果与边界

运行 `./run.sh` 后，在交互提示中执行 `/context-budget 1535`，再提交一个需要多步查询的任务。短任务可能不触发压缩；只有待发消息正文超过预算才会触发。日志会记录完整轨迹字符数、压缩保留内容和压缩后长度，随后按实际顺序打印准备好的消息。若没有触发，可依据日志继续调低预算；若必要状态也放不下，则应提高预算。

本课唯一代码起点是 Lesson 05：保留规划、工具和模型调用，只增加上下文预算管理。结构化状态方案不做跨任务记忆、token 精确计量或语义摘要；工具失败时 Agent 也还不能依据明确反馈改变行动，下一课将增加有限修正。

## 总结

上下文预算触发时，本课用目标、最新计划和已验证观察替换旧执行轨迹，尽可能在缩短消息的同时保留继续任务必需的信息。压缩由本地代码执行，超限也会显式失败；它不是 LLM 摘要，也不保证保留程序未建模的信息。