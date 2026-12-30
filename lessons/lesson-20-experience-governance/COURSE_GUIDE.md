# Lesson 20：治理 Agent 经验的合并、冲突与退役

Lesson 15 已能保存并检索经过 final 来源验证的工具顺序，但重复成功证据不会合并，后来验证出的不同路线也可能与旧经验同时被检索。本课在保留原逐步规划流程的基础上，为经验增加版本状态，让新证据决定哪些记录继续参与后续任务。

## 本课流程

```mermaid
flowchart TD
    task["用户任务"] --> retrieve["只检索 active 经验"]
    retrieve --> context["工具说明 + active 经验提示"]
    context --> plan["Lesson 15 PlanningAgent 逐步规划"]
    plan --> tool["每轮执行一个工具并追加真实观察"]
    tool --> plan
    plan --> final["final 来源校验"]
    final -->|通过且有成功轨迹| reconcile["reconcile_verified"]
    final -->|失败| stop["不治理、不保存"]
    reconcile -->|相同路线| merge["合并来源证据或标记 duplicate"]
    reconcile -->|新路线| replace["新版本 active，旧版本 superseded"]
    replace --> prune["按上限清理非活动记录"]
    merge --> next["后续检索只返回 active"]
    prune --> next
    obsolete["显式标记 obsolete"] --> next
```

同一经验概念由完全相同的规范化触发词列表界定。相同工具顺序只合并新的来源证据；不同顺序的最新验证记录成为 active，旧记录保留为 superseded。obsolete 由调用方显式标记。所有状态转换均由本地确定性规则执行，模型不裁决经验的真假或冲突。

## 核心数据结构

初始请求由应用指令、工具目录、当前检索到的 active 经验和用户任务组成：

```python
[
    # 程序预设：规划规则、当前工具说明及 ExperienceGovernance 返回的 active 经验
    {"role": "system", "content": "...planning instructions... Background: ..."},
    # 用户自定义输入：本轮要完成的订单或物流任务
    {"role": "user", "content": "Find shipping status for ORD-1001"},
]
```

模型计划和 final 继续使用 Lesson 15 的结构化 JSON 文本协议。下例展示 final 文本；来源门槛会将 `sources` 与本次实际成功执行的工具名称集合比较：

```json
{
  "type": "final",
  "category": "shipping",
  "summary": "订单物流状态已确认。",
  "sources": ["lookup_order", "lookup_shipment"]
}
```

治理文件支持 Lesson 15 的 v1 和本课 v2。读取 v1 时，记录被视为 `active`、`revision=1`；首次实际写入时整体升级到 v2：

```jsonc
{
  "version": 2,
  "experiences": [
    {
      "id": "稳定的经验版本 ID",
      "trigger_terms": ["shipping", "status"], // 从成功任务抽取，不含订单号
      "tool_sequence": ["lookup_order", "lookup_shipment"], // 本次实际成功顺序
      "evidence_sources": ["lookup_order", "lookup_shipment"], // final 检查接受的来源
      "verified": true,
      "status": "active", // active、superseded 或 obsolete
      "revision": 2,
      "superseded_by": "" // 旧版本被替代时指向新版本 ID
    }
  ]
}
```

v2 仍不存储任务原文、订单号、参数、模型摘要或用户事实。写入通过同目录临时文件和 `os.replace` 原子替换；读取会严格校验 schema 与状态，不会静默覆盖损坏文件。检索仅将 active 项转换为 Lesson 15 的 `Experience` 视图传给既有提示构造流程，治理字段不会变成模型工具指令。

模型请求和响应仍遵循 Chat Completions。下面的返回结构用 `assistant` 承载模型生成的 final 文本：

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
        "content": "{\"type\":\"final\",\"category\":\"shipping\",\"summary\":\"...\",\"sources\":[\"lookup_order\"]}"
      },
      "finish_reason": "stop"
    }
  ]
}
```

请求里的 `system` 表示程序规则和检索到的背景，`user` 表示用户任务或应用追加的工具观察；返回里的 `assistant` 表示模型生成内容。示例 `finish_reason=stop` 只表示这一轮生成正常结束，不代表来源校验或经验治理成功。常见取值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)，不同兼容服务可能有差异。

## 运行时场景

先运行离线治理演示；它使用临时目录，不需要 API Key，也不会修改课程运行用的经验文件：

```bash
cd lessons/lesson-20-experience-governance
./run.sh --demo-governance
```

典型输出如下：

```text
Task family: shipping status
First verified trace: created
Repeated evidence: merged
Conflicting verified trace: superseded
Active sequence after conflict: ['lookup_shipment']
Matches after obsolete: 0
Retired records: 2
```

演示依次创建经验、合并新增来源、用已验证冲突路线替代旧活动版本，再显式退役当前版本。之后对同类任务检索不到任何记录，说明非 active 经验不会进入后续上下文。完整模型流程则在 `Task:` 提示输入：

```text
Find shipping status for ORD-1001
```

只有规划流程成功返回且 final 来源门槛通过后，入口才调用治理 API。离线测试覆盖状态转换、v1 迁移与原子存储：

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 关键代码

入口只把成功运行交给治理层处理：

```python
result = agent.run(client, messages, registry, preferred_tool_sequence=sequence)

if result.tool_executions:
    outcome = experience_store.reconcile_verified(
        task,
        [execution.name for execution in result.tool_executions],
        result.response.sources,
    )
```

`PlanningAgent.run()` 在返回前已经校验 final 来源；异常路径不会执行 `reconcile_verified()`。治理层按触发词概念键和实际工具顺序确定动作：

```python
if active and active.tool_sequence == tools:
    # 合并新增来源；完全重复则返回 duplicate
    ...
else:
    # 新验证路线取代 active 版本，或创建/重新激活版本
    ...
```

`find_relevant()` 过滤所有 `status != "active"` 的记录；`mark_obsolete()` 只接受 active ID。非活动记录按插入顺序限量保留，默认上限为 50 条。

## 课程递进与边界

唯一代码起点是 Lesson 15：保留其跨任务触发词、工具顺序、来源证据、相似度检索、逐步 PlanningAgent 和 final 来源门槛。本课新增的是经验合并、版本替代、显式退役、非活动清理和旧格式迁移；工具执行与模型协议不变。

精确触发词匹配可能把语义相近的任务分成不同概念，latest verified wins 也假定最新证据优先。系统不做自动时间衰减或模型裁决，真实业务可按需要增加人工审核策略；当前模块管理跨任务经验，不保存单次任务的执行进度。

## 总结

经验治理不是让模型决定“该相信哪条记忆”，而是把验证结果映射为可审查、可测试的状态转换。只有 active 经验继续影响新任务，重复、冲突和退役的处理则由确定性代码负责。
