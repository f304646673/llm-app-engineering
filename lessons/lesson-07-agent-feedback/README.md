# Lesson 07：基于反馈的 Agent 自我修正

## 需求引子

Lesson 05 能根据工具观察调整计划，但工具调用失败或最终答复漏掉工具来源时，Agent 仍缺少有界的修正路径。本课直接扩展它的规划循环，将可诊断的工具错误和 final 检查结果作为下一次模型请求的反馈。Lesson 06 的上下文压缩是相邻能力，不是本课的代码依赖。

## 核心流程

```mermaid
flowchart TD
    task["输入一条任务"] --> context["Lesson 05 ContextBuilder 组装初始上下文"]
    context --> model["模型提出计划或 final"]
    model --> plan["执行计划中的首个工具"]
    plan --> error{"工具成功？"}
    error -- "否" --> tool_feedback["记录错误并反馈"]
    error -- "是" --> observe["记录工具观察"]
    tool_feedback --> bounded["在修正与决策预算内继续"]
    observe --> bounded
    bounded --> model
    model --> check["校验 final 来源"]
    check -- "不匹配" --> final_feedback["反馈缺失或多余来源"]
    final_feedback --> bounded
    check -- "通过" --> result["展示成功摘要与来源"]
        check -- "通过" --> result["展示成功答复与来源"]
    check -- "通过" --> result["展示成功答复与来源"]
```

反馈只属于当前任务；网络/API 错误和无效计划协议不会被自动重试。修正次数与模型决策次数分别受限，观察和反馈按消息追加到后续请求。

## 模块边界

- `app/feedback/`：定义反馈记录、修正上限异常和 final 来源检查器。
- `app/planning/engine.py`：延续 Lesson 05 的计划执行和重规划，在工具失败或 final 检查失败时驱动有限修正。
- `app/context/`：只使用 Lesson 05 的 ContextBuilder 组装 system 规则、工具说明和任务，不包含上下文压缩。
- `app/tools/`、`app/model/`、`app/output/`：延续工具注册表、模型客户端及结构化 final 契约。
- `main.py`：接收一条任务并展示检查通过后的结果，不读写跨任务状态。

## 运行和测试

`./run.sh` 会在前台启动单次任务入口。普通任务和 `/demo` 场景都会调用真实 LLM，因此需要在仓库根目录 `.local/.env` 设置 `LLM_API_KEY` 和 `LLM_MODEL`。场景指令会引导模型尝试指定行为，但不强制模型输出，实际结果可能不同。

`.local/.env` 配置示例：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

```bash
cd lessons/lesson-07-agent-feedback
./run.sh
```

自动化离线测试使用 mock 模型，不需要 API Key；它负责稳定验证失败反馈、场景指令和修正上限。运行时 `/demo` 则使用真实模型：

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 运行时场景

每个场景都按同一方式启动：执行 `./run.sh`，然后在 `Task:` 提示输入对应的 `/demo N`。每次启动处理一条任务后退出，因此三个场景分别启动。演示使用场景专属 system 指令、真实 ModelClient、工具注册表和正式 PlanningAgent；响应及是否触发目标错误由 LLM 决定。

### 场景一：工具错误后修正计划

启动并输入：

```bash
./run.sh
```

```text
/demo 1
```

场景指令要求模型先请求未知的 `unknown_tool`，收到工具错误后再改用 `lookup_order`。若模型遵循指令，运行中会看到：

```text
[演示] LLM 场景 1，模型将尝试按场景指令运行。
[流程] 工具 unknown_tool 执行失败，将错误反馈给下一次 LLM：unknown tool: unknown_tool
[流程] 已将修正反馈加入下一次 LLM 上下文：kind=tool_error，attempt=1，...
[流程] 调用工具 lookup_order，入参=...
Summary: Order ORD-1001 is in transit.
Sources: lookup_order
```

### 场景二：final 缺少来源后修正

启动并输入：

```bash
./run.sh
```

```text
/demo 2
```

场景指令要求模型先返回缺少来源的 final，再根据校验反馈补齐来源。若模型遵循指令，运行中会看到：

```text
[演示] LLM 场景 2，模型将尝试按场景指令运行。
[流程] LLM 响应解析为 final：...，sources=[]
[流程] final 校验失败，反馈给下一次 LLM：missing tool sources: lookup_order
[流程] 已将修正反馈加入下一次 LLM 上下文：kind=final_check，attempt=1，...
[LLM上下文] ... Execution feedback (final_check, correction 1): missing tool sources: lookup_order ...
[流程] LLM 响应解析为 final：...，sources=['lookup_order']
Summary: Order ORD-1001 is in transit.
Sources: lookup_order
```

### 场景三：final 持续不合格，修正额度耗尽

启动并输入：

```bash
./run.sh
```

```text
/demo 3
```

场景指令要求模型持续遗漏来源，且 Agent 只允许一次修正。若模型连续两次遗漏 `lookup_order`，Agent 会报额度错误并退出，不打印成功摘要：
场景指令要求模型持续遗漏来源，且 Agent 只允许一次修正。若模型连续两次遗漏 `lookup_order`，Agent 会报额度错误并退出，不展示成功答复：
场景指令要求模型持续遗漏来源，且 Agent 只允许一次修正。若模型连续两次遗漏 `lookup_order`，Agent 会报额度错误并退出，不展示成功答复：

```text
[演示] LLM 场景 3，模型将尝试按场景指令运行。
[流程] final 校验失败，反馈给下一次 LLM：missing tool sources: lookup_order
[流程] LLM 响应解析为 final：...，sources=[]
[流程] final 校验失败，反馈给下一次 LLM：missing tool sources: lookup_order
Agent feedback failed: maximum correction attempts reached (1): missing tool sources: lookup_order
```

### 真实模型任务

不输入 `/demo` 时，入口同样把任务发送到真实模型，只是不附加场景引导。所有真实 LLM 运行都有随机性：如果模型直接选对工具或一次写对来源，对应失败流程就不会出现；重试场景指令也不能保证复现。需要确定性验证时运行上方离线单测。

```bash
./run.sh
```

```text
Find the shipping status for ORD-1001
```

成功摘要只在来源检查通过后展示。运行时完整保留当前任务消息；`max_steps` 限制模型决策轮数，`max_corrections` 限制可修正错误次数。
最终答复只在来源检查通过后展示。运行时完整保留当前任务消息；`max_steps` 限制模型决策轮数，`max_corrections` 限制可修正错误次数。
最终答复只在来源检查通过后展示。运行时完整保留当前任务消息；`max_steps` 限制模型决策轮数，`max_corrections` 限制可修正错误次数。

## 课程演进

Lesson 07 的唯一代码起点是 Lesson 05。它选择性延续计划/重规划、ContextBuilder、模型/输出契约、工具注册表和实时日志，并新增结构化反馈、final 来源检查和独立修正预算。Lesson 06 的上下文压缩仍是独立主题，不复制其 AgentContextManager；本课以有界决策和修正次数限制消息增长。

本课不沉淀跨任务经验，也不判断自然语言摘要是否语义正确。后续 Lesson 15 从已验证轨迹提炼可复用经验，解决相似任务重复犯错的问题。
本课不沉淀跨任务经验，也不判断最终答复内容的语义真实性。后续 Lesson 15 从已验证轨迹提炼可复用经验，解决相似任务重复犯错的问题。
本课不沉淀跨任务经验，也不判断最终答复内容的语义真实性。后续 Lesson 15 从已验证轨迹提炼可复用经验，解决相似任务重复犯错的问题。

## 非目标

不实现网络重试、无限循环、长期记忆或语义事实核查。来源集合检查只验证工具引用与本任务实际执行记录一致。