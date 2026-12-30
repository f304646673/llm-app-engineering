# Lesson 24：Agent Skills 的发现与渐进加载

## 需求引子

Lesson 04 已能在有界循环中调用工具，并把真实观察交回模型继续处理。但每次任务都只看到通用指令和工具说明；作者无法把某类任务的专门步骤和参考资料单独组织起来，也不能只在相关任务出现时再加载它们。本课用本地 Skill 包解决这个缺口。

Skill 是可检查的任务说明和参考资料，不是新工具。模型先从轻量目录中选择一个 Skill；应用验证选择后才读取该包的正文和声明引用，再把内容交给 Lesson 04 的工具循环。

## 流程

```mermaid
flowchart TD
    task["用户任务"] --> discover["SkillCatalog 读取各包元数据"]
    discover --> select["SkillSelector 发送任务和轻量目录"]
    select --> chosen{"选择有效 Skill？"}
    chosen -->|是| load["加载所选 SKILL.md 正文和 references"]
    chosen -->|否| empty["不加载 Skill 内容"]
    load --> context["ContextBuilder 组合规则、工具和 Skill 背景"]
    empty --> context
    context --> loop["Lesson 04 AgentLoop 请求 tool_call 或 final"]
    loop --> action{"动作类型？"}
    action -->|tool_call| execute["校验并执行一个已注册工具"]
    execute --> observe["追加真实工具观察"]
    observe --> loop
    action -->|final| finish["解析结构化客服答复"]
```

## 核心数据结构

Skill 包以 `skills/<skill-name>/SKILL.md` 为入口。frontmatter 用 JSON 对象语法（YAML 的一个子集），其中 `name` 必须和目录名相同，`description` 供发现阶段使用，`references` 可列出只在选中后加载的包内 Markdown 文件：

```yaml
---
{
  "name": "shipping-status",
  "description": "Use when the user asks where an order or shipment is and provides an order ID.",
  "references": ["references/shipping-status.md"]
}
---
# Shipping status workflow
1. Look up the order.
2. Use the tracking number returned by the order tool to look up the shipment.
```

选择阶段的消息只携带选择规则、用户任务和本地发现的名称/描述，不包含 Skill 正文或引用内容：

```python
[
    # 程序预设：SkillSelector 的选择规则
    {"role": "system", "content": "Choose one Skill from the catalog or return null..."},
    {
        # 用户任务来自本轮输入；skills 元数据由程序从本地 Skill 包发现
        "role": "user",
        "content": '{"task":"Find shipping status for ORD-1001","skills":[{"name":"shipping-status","description":"..."}]}'
    }
]
```

选择有效名称后，`ContextBuilder` 把应用规则、工具描述和所选 Skill 正文/引用放在 `system` 消息，把当前任务放在 `user` 消息。`AgentLoop` 每轮最多执行一个工具，并将模型工具请求和真实工具观察追加到后续消息：

```json
{"type":"tool_call","name":"lookup_order","arguments":{"order_id":"ORD-1001"}}
```

下一轮请求中的观察由应用根据 `lookup_order` 的实际返回值构造；例如 tracking number 是 `TRK-1001` 时，模型再提出 `lookup_shipment` 请求。这里的 `tool_call` 是 Chat Completions 正文中的本地 JSON 协议，不是供应商原生的 `tool_calls` 字段。

Chat Completions 响应的外层结构示例：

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
        "content": "{\"type\":\"tool_call\",\"name\":\"lookup_order\",\"arguments\":{\"order_id\":\"ORD-1001\"}}"
      },
      "finish_reason": "stop"
    }
  ]
}
```

请求消息中的 `system` 表示程序规则和已加载背景，`user` 表示用户任务或应用追加的工具观察；返回消息中的 `assistant` 则表示模型生成的内容。示例 `finish_reason="stop"` 只表示这一轮生成正常结束，不表示整个工具循环已完成；正文仍可能是工具请求。其他取值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)，兼容服务之间可能存在差异。

## 运行时场景

从 Lesson 24 目录启动程序：

```bash
./run.sh
```

在 `Task:` 提示中粘贴：

```text
Find shipping status for ORD-1001
```

正常情况下先看到 Skill 选择请求；该请求只有 `shipping-status` 的名称和描述。选中后，流程显示 Skill 正文及参考资料被加载，后续请求中可见这些内容。工具循环可能依次查询订单和物流，并把订单结果里的 tracking number 用于下一次调用。模型也可能返回不同措辞；稳定验收点是未选中时不加载 Skill、选择阶段不泄露正文、后续请求只包含所选包内容，以及真实工具观察进入后续消息。

Skill 的 `sources` 由模型按已使用工具填写，应用只沿用结构化响应字段解析，不额外比对来源列表与工具轨迹。离线测试使用 mock 模型，不需要 API Key：

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 课程递进与边界

唯一代码起点是 Lesson 04。它提供模型客户端、Context、有界工具循环、结构化响应和本地工具。本课保留这一完整闭环，只新增本地 Skill 包契约、目录发现、严格选择及选中后渐进加载；相同的物流任务由“模型直接使用工具循环”变为“模型先发现并加载相关任务说明，再按其步骤使用工具”。

Skill 不注册工具，也不保存跨任务经验。当前只支持一次选择一个本地 Skill、JSON frontmatter 子集和包内 Markdown 引用；多 Skill 组合、远程分发和更广泛格式兼容属于后续独立扩展。