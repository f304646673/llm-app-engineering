# Lesson 07：基于反馈的 Agent 自我修正

## 需求引子

Lesson 06 已能在长任务中压缩上下文并保留目标、计划和工具观察，但工具调用失败或最终答复漏掉工具来源时，Agent 仍缺少有界的修正路径。本课将可诊断的工具错误和 final 检查结果作为下一次模型请求的反馈。

## 核心流程

```mermaid
flowchart TD
    task["输入一条任务"] --> context["Lesson 06 构造并管理上下文"]
    context --> model["模型提出计划或 final"]
    model --> plan["执行计划中的首个工具"]
    plan --> error{"工具成功？"}
    error -- "否" --> tool_feedback["记录错误并反馈"]
    error -- "是" --> observe["记录工具观察"]
    tool_feedback --> bounded["在修正与决策预算内继续"]
    observe --> bounded
    bounded --> context
    model --> check["校验 final 来源"]
    check -- "不匹配" --> final_feedback["反馈缺失或多余来源"]
    final_feedback --> bounded
    check -- "通过" --> result["展示成功摘要与来源"]
```

反馈只属于当前任务；网络/API 错误、无效计划协议和上下文预算错误不会被自动重试。修正次数与模型决策次数分别受限。

## 模块边界

- `app/feedback/`：定义反馈记录、修正上限异常和 final 来源检查器。
- `app/planning/engine.py`：延续 Lesson 06 的计划执行和重规划，在工具失败或 final 检查失败时驱动有限修正。
- `app/context/`：延续上下文构造与压缩，保留目标、计划、工具观察和反馈。
- `app/tools/`、`app/model/`、`app/output/`：延续工具注册表、模型客户端及结构化 final 契约。
- `main.py`：接收一条任务并展示检查通过后的结果，不读写跨任务状态。

## 运行和测试

真实模型运行需要根目录 `.local/.env` 中的 `LLM_API_KEY` 和 `LLM_MODEL`。脚本会在前台运行并使用本课独立环境：

```bash
cd lessons/lesson-07-agent-feedback
./run.sh
```

输入示例任务：

```text
Task: Find the shipping status for ORD-1001
```

离线测试不需要 API Key：

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互

模型可能直接选对工具；下面的未知工具分支由离线测试稳定模拟。每次请求前以青色 `[LLM上下文]` 逐条列出实际待发消息，ModelClient 返回后以绿色 `[LLM响应]` 显示归一文本；解析、工具和反馈事件使用洋红色 `[流程]`，并在相应动作发生时输出：

```text
Task: Find the shipping status for ORD-1001
[流程] 调用工具 lookup_order_typo，入参=...
[流程] 工具 lookup_order_typo 执行失败，将错误反馈给下一次 LLM：unknown tool: lookup_order_typo
[流程] 已将修正反馈加入下一次 LLM 上下文：kind=tool_error，attempt=1，...
[LLM上下文] 第 2 次 LLM 上下文消息[...] role=user content="Execution feedback (tool_error, correction 1): ..."
[流程] 调用工具 lookup_order，入参=...
[流程] final 校验失败，反馈给下一次 LLM：missing tool sources: lookup_order
Agent planning steps: 4
Correction attempts: 2
Summary: Order ORD-1001 is in transit.
Sources: lookup_order
```

可能结果包括工具错误后重规划、final 来源缺失后修订，或预算耗尽后明确失败。成功摘要只在来源检查通过后展示。`AGENT_CONTEXT_MAX_CHARS` 可调整当前任务的上下文字符预算；预算过小时必要状态无法保留，任务会失败而不会静默丢弃状态。

## 课程演进

Lesson 07 的唯一代码起点是 Lesson 06。它选择性延续计划/重规划、AgentContextManager、ContextBuilder、模型/输出契约、工具注册表和实时日志；没有复制 Lesson 06 之外的实现，也不运行时导入其他 Lesson。Lesson 06 解决长任务状态挤占上下文的问题；本课新增结构化反馈、final 来源检查和独立修正预算，让这些既有上下文能力实际驱动行动变化。

本课不沉淀跨任务经验，也不判断自然语言摘要是否语义正确。后续 Lesson 15 从已验证轨迹提炼可复用经验，解决相似任务重复犯错的问题。

## 非目标

不实现网络重试、无限循环、长期记忆或语义事实核查。来源集合检查只验证工具引用与本任务实际执行记录一致。