# Lesson 05：Agent 任务规划与动态重规划

## 需求引子

Lesson 04 的 AgentLoop 能逐轮选择工具，但没有显式计划；它的动作轨迹不容易检查，也难以看出新观察如何改变后续步骤。退款等固定流程由 Lesson 14 的 Workflow 处理，本课关注路径未知的开放任务。

## 核心原理

```mermaid
flowchart TD
    task["用户输入一条任务"] --> context["应用组合任务和可用工具说明"]
    context --> request["请求大模型拆解目标并返回有序计划"]
    request --> validate["应用校验计划字段、工具名和参数"]
    validate --> next{"大模型认为任务已完成？"}
    next -- "尚未完成" --> execute["应用只执行计划中的第一步"]
    execute --> result["工具返回订单或物流数据"]
    result --> append["应用将工具结果作为观察追加到上下文"]
    append --> request
    next -- "已完成" --> final["解析并校验结构化最终答复"]
    final --> display["主程序显示摘要和来源"]
```

计划是一份可检查、可修订的提案，不是一次性执行的批处理。Agent 每轮只执行第一步；工具观察会连同上一份计划返回模型，模型可调整后续动作。模型决策次数有上限，任务结束使用既有 `category`、`summary`、`sources` 响应契约。

## 模块与目录

- `app/planning/protocol.py`：校验计划目标、步骤及最终响应。
- `app/planning/engine.py`：执行计划首步、收集观察、推进重规划并限制决策次数。
- `app/context/`、`app/model/`、`app/output/`、`app/console.py`：选择性延续 Lesson 04 的上下文、模型、结构化响应和实时日志边界。
- `app/tools/`：延续 Lesson 04 的工具协议、白名单注册表及订单/物流 fixture。
- `main.py`：处理一条任务输入，展示每次计划、工具观察和最终摘要，不保留跨轮状态。

## 运行和测试

```bash
cd lessons/lesson-05-agent-planning
./run.sh
```

首次运行会自动创建本课 `.venv`；如果系统没有 venv 支持，由于本课无第三方依赖，脚本会警告并使用系统 Python。真实模型对话需要仓库根目录 `.local/.env` 中的模型参数；将示例占位符替换为自己的值，每项单独一行：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

不需要 API Key 的离线测试：

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 使用步骤与预期结果

1. 在仓库根目录 `.local/.env` 配置模型参数，然后启动：

    ```bash
    cd lessons/lesson-05-agent-planning
    ./run.sh
    ```

2. 输入一个需要连续查询的任务：

代表性交互（上下文正文较长处以省略号缩写；稳定验收点是消息顺序、工具观察和事件在下一请求前出现）：
任务正文（直接粘贴到程序的 `Task:` 提示中）：

```text
Track ORD-1001
```

代表性日志（上下文正文较长处以省略号缩写；稳定验收点是消息顺序、工具观察和事件在下一请求前出现）：

```text
[流程] 第 1 次 LLM 上下文组装完成，消息数=2
[LLM上下文] 第 1 次 LLM 上下文消息[1/2] role=system content="...instructions... Background: ...tools..."
[LLM上下文] 第 1 次 LLM 上下文消息[2/2] role=user content="Track ORD-1001"
[流程] 第 1 次 LLM 请求开始，当前上下文消息数=2
[LLM响应] 第 1 次 LLM 响应 content="{\"type\":\"plan\",...}"
[流程] LLM 响应解析为计划：goal=Track ORD-1001；下一工具=lookup_order，arguments=...
[流程] 调用工具 lookup_order，入参=...
[流程] 工具 lookup_order 返回：...
[流程] 已将模型计划和工具观察加入下一次 LLM 上下文：Tool result for lookup_order: ...
[LLM上下文] 第 2 次 LLM 上下文消息[...] role=assistant content="...previous plan..."
[LLM上下文] 第 2 次 LLM 上下文消息[...] role=user content="Tool result for lookup_order: ..."
[流程] 第 2 次 LLM 请求开始，当前上下文消息数=...
[LLM响应] 第 2 次 LLM 响应 content="{\"type\":\"plan\",...}"
Agent planning steps: 3
Summary: Order ORD-1001 is in transit.
Sources: lookup_order, lookup_shipment
```

上下文按发送顺序逐条输出为青色 `[LLM上下文]`，ModelClient 归一响应以绿色 `[LLM响应]` 输出，计划和工具事件使用洋红色 `[流程]`；TTY 下逐条刷新，重定向时无 ANSI。展示待发上下文和每次计划让消息拼接、行动顺序可见；只执行第一步并返回观察，能证明后续计划建立在真实工具结果上，而不是预先盲目执行。单次输入处理完毕后程序退出，不保留 Session 或 Memory。

## 课程中的承上启下

本课唯一代码父课是 Lesson 04，选择性继承 ContextBuilder、ModelClient、结构化 final parser、实时日志和工具白名单。Lesson 02 的响应契约经父课承接，不作为第二个代码起点。本课新增可检查的目标/步骤计划，并根据每次工具观察修订计划；与 Lesson 04 直接选择工具动作相比，模型现在必须先说明目标和下一步。Lesson 14 的确定性 Workflow 是另一条扩展，不属于本课依赖。

本课仍把完整对话和工具观察不断追加到模型上下文；长任务最终会超出上下文预算。Lesson 06 将在保留目标、计划和已验证事实的前提下管理并压缩 Agent 执行上下文。

## 本课边界

本课不做 Session、Memory、RAG、固定 Workflow、分支搜索、跨任务经验复用、反馈纠错、上下文压缩或多 Agent。计划和工具参数仍需严格校验；工具副作用与 Agent 计划均不构成固定业务规则的替代品。