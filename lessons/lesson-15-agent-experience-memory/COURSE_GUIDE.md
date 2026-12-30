# Lesson 15：让 Agent 复用经过验证的任务经验

Lesson 05 的规划 Agent 会依据工具观察逐步重规划，但每个新任务仍需重新发现可行的工具顺序。本课把成功轨迹压缩为通用触发词、工具顺序和来源证据，在相似任务中检索并作为规划偏好；经验不保存订单号或工具参数，也不能取代当前模型计划。

## 本课流程

```mermaid
flowchart TD
    task["用户任务"] --> search["ExperienceStore 提取词项并检索"]
    search --> background["工具说明 + 命中经验加入 system background"]
    background --> model["模型提出当前候选计划"]
    model --> choose{"候选中有经验建议工具？"}
    choose -->|有| prefer["选择匹配步骤，使用当前参数"]
    choose -->|无| fallback["执行模型首步，停用该经验顺序"]
    prefer --> execute["只执行一个工具"]
    fallback --> execute
    execute --> observation["实际观察追加到下一轮上下文"]
    observation --> model
    model --> final["解析 final 并校验来源集合"]
    final -->|通过| save["保存通用触发词、工具顺序和来源"]
    final -->|失败| stop["任务失败，不保存、不自动修正"]
```

请求模型前，入口先把当前工具说明和检索到的经验提示合成一段背景文本，代码中称为 `background`；`ContextBuilder` 再把它与程序指令放进 `system` 消息。这个 system 消息连同用户任务构成初始上下文；完整上下文是每轮发送的有序 `messages`，之后还会追加模型计划和工具观察。下文会沿着这条构造路径展开。

经验是软偏好，不是固定工作流：规划器只会从模型本轮已经提出的步骤中选出匹配经验的工具；模型没有提出建议工具时，就沿当前计划首步继续。每轮执行一个工具，真实观察进入下一次请求，后续参数由模型根据当前任务事实提出。

## 核心数据结构

一次任务的初始 Chat Completions 消息由程序规则、工具说明、可选经验提示和用户任务构成：

```python
[
    # 程序预设：PLANNING_INSTRUCTIONS、当前工具说明及检索到的经验提示
    {"role": "system", "content": "...planning instructions... Background: ..."},
    # 用户自定义输入：用户在 Task: 提示中输入的任务
    {"role": "user", "content": "Find shipping status for ORD-1001"},
]
```

规划器接受严格的 JSON 计划，`steps` 按模型提出的顺序排列。首轮计划可以只提出订单查询：

```json
{
  "type": "plan",
  "goal": "Find the shipping status",
  "steps": [
    {"description": "Look up the order", "tool": "lookup_order", "arguments": {"order_id": "ORD-1001"}}
  ]
}
```

应用执行首步后，把真实工具结果作为下一条 `user` 消息追加；模型再根据观察提出物流查询及其参数：

```python
[
    # 程序预设：规划规则与背景
    {"role": "system", "content": "...planning instructions... Background: ..."},
    # 用户自定义输入：当前任务
    {"role": "user", "content": "Find shipping status for ORD-1001"},
    # 模型生成：上一轮计划
    {"role": "assistant", "content": "{\"type\":\"plan\",\"goal\":\"Find shipping status\",\"steps\":[...]}"},
    # 应用生成：lookup_order 的真实工具观察
    {"role": "user", "content": "Tool result for lookup_order: {\"tracking_number\": \"TRK-1001\"}"},
]
```

下一轮模型可以据此提出 `lookup_shipment`，并把观察中的 tracking number 放入当前参数。应用不从旧任务填充参数，也不执行整批步骤；经验里的 `tool_sequence` 只用于在当前轮 `steps` 中挑选匹配项。

经验文件结构示例如下：

```jsonc
{
  "version": 1,
  "experiences": [
    {
      "id": "稳定的内容摘要 ID",
      "trigger_terms": ["shipping", "status"], // 从成功任务抽取并规范化
      "tool_sequence": ["lookup_order", "lookup_shipment"], // 本次实际执行顺序
      "evidence_sources": ["lookup_order", "lookup_shipment"], // final 检查接受的来源
      "verified": true // 仅在成功工具轨迹通过来源检查后写入
    }
  ]
}
```

任务原文、订单号、工具参数、模型摘要和用户事实都不持久化。写入使用同目录临时文件再原子替换；结构损坏时明确报错，不把坏文件当作空库覆盖。

模型每一轮都通过 Chat Completions 返回文本。下面展示一轮计划响应的外层结构：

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
        "content": "{\"type\":\"plan\",\"goal\":\"Find shipping status\",\"steps\":[...]}"
      },
      "finish_reason": "stop"
    }
  ]
}
```

请求里的 `system` 表示程序预设规则和背景，`user` 表示用户任务或应用追加的工具观察；返回里的 `assistant` 表示模型生成的计划或 final 文本，因此两边 `role` 的含义不同。`finish_reason=stop` 表示这一次生成正常结束，不代表 Agent 整项任务成功；应用还要解析计划、执行工具并检查 final 来源。常见取值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)，不同兼容服务可能有差异。

## 运行时场景

进入课程目录并运行程序：

```bash
cd lessons/lesson-15-agent-experience-memory
./run.sh
```

第一次在 `Task:` 后输入以下任务：

```text
Find shipping status for ORD-1001. Look up the order first, then use its returned tracking number to check the shipment.
```

成功完成后，程序校验 final 的 `sources` 与本次成功执行工具集合一致，再保存通用经验。之后重启并输入仅更换订单号的任务：

```text
Find shipping status for ORD-1002. Look up the order first, then use its returned tracking number to check the shipment.
```

订单号会在词项提取时移除，因此示例的触发词稳定一致。第二次运行可观察经验命中日志和 system context 中的 `Verified experience hints`；如果模型当前候选包含建议工具，执行器会优先选择它。模型/API、工具或来源校验失败时不保存经验，也不进行自动修正。离线测试命令如下：

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 关键代码

### 从工具说明和经验提示构造 `background`

这里的 `instructions`（应用指令）是 `main.py` 预先定义的 `PLANNING_INSTRUCTIONS`，不是用户输入。它要求模型按指定 JSON 格式提出计划和最终答复、每轮只执行一步并依据真实工具观察重新规划，最终只引用成功使用的工具且不得编造结果。它定义每次任务都遵守的流程规则；`background` 则随当前任务提供工具说明和命中的经验提示。两者都会由 `ContextBuilder` 放进 `system` 消息，因此前面初始消息示例中的 `system` 内容由这两部分组成。

在 Lesson 15，入口先把工具说明与检索到的经验提示拼成 `background`，再交给 `ContextBuilder`。所以，`background` 是**完整上下文中的一段背景内容**，不是整份上下文，也不是 Chat Completions 请求的独立字段。

```mermaid
flowchart TD
  task["用户任务"] --> search["ExperienceStore 检索相关经验"]
  tools["ToolRegistry 工具说明"] --> combine["拼成 background 文本"]
  search --> render["render_experiences 渲染经验提示"]
  render --> combine
  combine --> builder["ContextBuilder"]
  instructions["程序预设 PLANNING_INSTRUCTIONS"] --> builder
  task --> builder
  builder --> initial["初始 messages：system 含 instructions + background；user 含任务"]
  initial --> loop["PlanningAgent 复制为 current_messages"]
  loop --> request["ModelClient 发送完整有序 messages"]
  request --> decision["解析计划并选择当前工具步骤"]
  decision --> observation["执行工具，得到真实观察"]
  observation --> append["追加 assistant 计划 + user 工具观察"]
  append --> request
```

`ContextBuilder` 会把 instruction 和 background 写入同一条 `system` 消息，把任务放入 `user` 消息；`ModelClient` 随后发送的是包含这些消息的完整 `messages` 列表。规划循环复制初始列表为 `current_messages`，因此 system background 会随每轮请求继续保留。工具观察不是 background 的一部分，而是每轮作为新的 `user` 消息追加；这让模型既能持续看到规则/工具说明/经验提示，也能看到本任务刚得到的动态事实。

下面是入口如何构造这段背景，再让 `ContextBuilder` 把它放进完整上下文：

```python
background = tool_registry.descriptions()
if experience_context:
    background = f"{background}\n\n{experience_context}"

context_builder = ContextBuilder(
    instructions=PLANNING_INSTRUCTIONS,
    background=background,
)
initial_messages = context_builder.build_messages(task)
```

命中的最高相关经验，其工具顺序还会作为独立的执行偏好传给规划器：

```python
experience_context = render_experiences(experiences)
preferred_tool_sequence = experiences[0].tool_sequence if experiences else ()
result = agent.run(
  client,
  initial_messages,
  tool_registry,
  preferred_tool_sequence=preferred_tool_sequence,
)
```

### 经验与当前计划冲突时

如果经验建议的下一工具出现在 LLM 当前轮返回计划的 `steps` 候选列表中，即使它不是首步，规划器也只把该候选步骤提到本轮执行位置，参数仍完全来自本轮模型返回。若建议工具不在该列表中，执行器就执行 LLM 计划里的首个步骤 `steps[0]`，而不是经验中记录的工具顺序；它会记录偏离，并关闭本任务剩余轮次的程序化顺序优先。不会向模型计划插入经验工具、回放旧参数、要求模型重试或自动修正。

```mermaid
flowchart TD
  proposal["解析本轮模型计划"] --> active{"经验顺序仍启用？"}
  active -->|否| first["选模型计划首步"]
  active -->|是| present{"当前候选包含下一条经验工具？"}
  present -->|是| match["选匹配候选步骤，使用模型给出的参数"]
  match --> advance["经验位置前进；序列结束则关闭偏好"]
  advance --> execute["执行本轮一个工具"]
  present -->|否| fallback["选模型计划首步并记录偏离"]
  fallback --> disable["关闭本任务后续的程序化顺序优先"]
  disable --> execute
  first --> execute
  execute --> observe["工具观察追加到 current_messages"]
  observe --> next["下一轮模型请求"]
```

这里的冲突处理针对“执行器是否重排候选”：发生冲突后，经验文本仍在初始 `system` background 中，模型下一轮仍能读到它并自行决定是否提出相同工具；但执行器不再把该工具从候选后面提到首位。若模型自己把它列为计划首步，仍按模型计划执行。这和重试或强制遵循历史顺序不同。

```python
active_preference = preferred_tool_sequence if preference_active else ()
next_step = self._select_step(action, active_preference, preference_index)

if preference_active and next_step.tool != preferred_tool_sequence[preference_index]:
  preference_active = False
  log_process("经验建议工具不在当前计划；按模型首步继续，本任务不再套用该经验顺序")
```

关闭的是执行器的确定性优先选择；原始经验提示仍留在 system background 中，模型可以把它作为参考，但执行器不会再改写之后计划的首步。离线回归测试验证首次冲突后，即使下一轮再次把旧建议工具列为候选第二步，仍执行模型首步。

成功路径只有在 `PlanningAgent.run()` 返回后才会保存。来源门槛要求 final 来源集合恰好对应本次成功执行的工具集合；未执行来源、漏报来源或工具失败都会让任务失败，不走写入路径。

## 课程递进与边界

唯一代码起点是 Lesson 05：保留逐步规划、工具执行、观察驱动重规划、ContextBuilder 和 ModelClient。本课增加跨任务经验检索与持久化，并让经验实际影响当前候选步骤的选择。关键词检索无法可靠处理同义表达，也不判断经验是否已过时；Lesson 20 继续处理重复证据、冲突路线与退役经验。

## 总结

经验记忆保存的是“某类成功任务曾采用什么工具顺序、依据哪些来源”，而不是复放旧任务。它为当前规划提供可检查的软偏好；当前参数与后续行动仍来自本次模型计划和真实工具观察。
