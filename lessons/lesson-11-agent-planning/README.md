# Lesson 11：Agent 任务规划与动态重规划

## 需求引子

Lesson 09 的 AgentLoop 能逐轮选择工具，但没有显式计划；它的动作轨迹不容易检查，也难以看出新观察如何改变后续步骤。退款等固定流程由 Lesson 10 的 Workflow 处理，本课关注路径未知的开放任务。

## 核心原理

```mermaid
flowchart TD
    task["用户输入 /plan 任务"] --> context["应用读取 Session 历史并加入可用工具说明"]
    context --> request["请求大模型拆解目标并返回有序计划"]
    request --> validate["应用校验计划字段、工具名和参数"]
    validate --> next{"大模型认为任务已完成？"}
    next -- "尚未完成" --> execute["应用只执行计划中的第一步"]
    execute --> result["工具返回订单或物流数据"]
    result --> append["应用将工具结果作为观察追加到上下文"]
    append --> request
    next -- "已完成" --> final["解析并校验结构化最终答复"]
    final --> display["主程序显示摘要和来源"]
    display --> session["短期 Memory 将摘要保存到当前 Session"]
```

计划是一份可检查、可修订的提案，不是一次性执行的批处理。Agent 每轮只执行第一步；工具观察会连同上一份计划返回模型，模型可调整后续动作。模型决策次数有上限，任务结束使用既有 `category`、`summary`、`sources` 响应契约。

## 模块与目录

- `app/planning/protocol.py`：校验计划目标、步骤及最终响应。
- `app/planning/engine.py`：执行计划首步、收集观察、推进重规划并限制决策次数。
- `app/console.py`：在模型请求前逐条输出实际上下文，并实时显示 Agent 阶段事件。
- `app/tools/`：复用 Lesson 08 的白名单订单和物流工具。
- `app/session/`、`app/memory/`、`app/retrieval/`、`app/workflow/`：保留前课会话、记忆、检索与固定退款流程。
- `main.py`：新增 `/plan <task>`，展示每次计划、工具观察和最终摘要。

## 运行和测试

```bash
cd lessons/lesson-11-agent-planning
./run.sh
```

首次运行会自动创建本课 `.venv`；如果系统没有 venv 支持，由于本课无第三方依赖，脚本会警告并使用系统 Python。真实模型对话需要仓库根目录 `.local/.env` 中的模型参数；将示例占位符替换为自己的值，每项单独一行：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

不需要 API Key 的离线测试：

```bash
PYTHON=.venv/bin/python
if [[ ! -x "$PYTHON" ]]; then PYTHON=python3; fi
PYTHONPATH=. "$PYTHON" -m unittest discover -s tests -v
```

## 使用步骤与预期结果

1. 启动程序并输入用户 ID；Session 继续隔离本轮短期历史。
2. 输入 `/plan Track ORD-1001`。模型应先提出 `lookup_order` 计划；应用执行后将订单中的 `TRK-1001` 作为观察。
3. Agent 应据观察产生下一份 `lookup_shipment` 计划，随后返回最终摘要并将其写入当前 Session。

代表性交互（上下文正文较长处以省略号缩写；稳定验收点是消息顺序、工具观察和事件在下一请求前出现）：

```text
[<session-id>] > /plan Track ORD-1001
[流程] 第 1 次 LLM 上下文组装完成，消息数=2
[流程] 第 1 次 LLM 上下文消息[1/2] role=system content="...instructions... Background: ...tools..."
[流程] 第 1 次 LLM 上下文消息[2/2] role=user content="Track ORD-1001"
[流程] 第 1 次 LLM 请求开始，当前上下文消息数=2
[流程] LLM 响应解析为计划：goal=Track ORD-1001；下一工具=lookup_order，arguments=...
[流程] 调用工具 lookup_order，入参=...
[流程] 工具 lookup_order 返回：...
[流程] 已将模型计划和工具观察加入下一次 LLM 上下文：Tool result for lookup_order: ...
[流程] 第 2 次 LLM 上下文消息[...] role=assistant content="...previous plan..."
[流程] 第 2 次 LLM 上下文消息[...] role=user content="Tool result for lookup_order: ..."
[流程] 第 2 次 LLM 请求开始，当前上下文消息数=...
Agent planning steps: 3
Summary: Order ORD-1001 is in transit.
Sources: lookup_order, lookup_shipment
[<session-id>] > /quit
```

每条 `[流程]` 消息在相应步骤发生时立即输出；TTY 中为洋红色，重定向时为纯文本。展示待发上下文和每次计划让消息拼接、行动顺序可见；只执行第一步并返回观察，能证明后续计划建立在真实工具结果上，而不是预先盲目执行。完整客服请求和 `/refund` Workflow 仍使用原有路径。

## 课程中的承上启下

本课从 Lesson 10 复制完整应用，承接 Session、Memory、RAG、工具循环及固定 Workflow。与 Lesson 09 的动态 Loop 相比，本课把 Agent 的目标与下一动作显式组织为可修订计划；与 Lesson 10 相比，开放任务由模型依据观察更新路径，而确定性的退款规则仍由 Workflow 控制。

本课仍把完整对话和工具观察不断追加到模型上下文；长任务最终会超出上下文预算。Lesson 12 将在保留目标、计划和已验证事实的前提下管理并压缩 Agent 执行上下文。

## 本课边界

本课不做分支搜索、跨任务经验复用、反馈纠错、上下文压缩或多 Agent。计划和工具参数仍需严格校验；工具副作用与 Agent 计划均不构成固定业务规则的替代品。