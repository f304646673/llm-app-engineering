# Lesson 13：基于反馈的 Agent 自我修正

## 需求引子

Lesson 12 已经能够管理长任务上下文，但 Agent 遇到工具调用错误，或最终答复没有引用实际工具结果时，仍可能直接失败或输出不完整结果。重复发送同一请求不代表行动已被修正。

## 核心原理

```mermaid
flowchart TD
    context["应用把目标、计划、工具观察和已有反馈放入上下文"] --> request["请求大模型判断下一步并返回计划或 final"]
    request --> action{"大模型返回计划还是最终答复？"}
    action -- "计划" --> validate["应用校验计划和工具参数"]
    validate --> tool["应用执行白名单工具"]
    tool --> tool_ok{"工具是否执行成功？"}
    tool_ok -- "失败且可诊断" --> tool_feedback["记录工具错误并追加反馈消息"]
    tool_feedback --> budget{"修正次数或总决策上限耗尽？"}
    budget -- "未耗尽" --> context
    budget -- "已耗尽" --> stop["停止任务并显示失败原因"]
    tool_ok -- "成功" --> observe["记录工具结果作为已验证观察"]
    observe --> context
    action -- "final" --> check["比较答复来源与本任务实际执行工具"]
    check --> valid{"来源是否准确且完整？"}
    valid -- "不符合" --> final_feedback["记录缺失或多余来源并反馈给模型"]
    final_feedback --> budget
    valid -- "符合" --> save["显示答复并把摘要写入当前 Session"]
```

反馈是当前任务内的结构化观察，会与目标、最新计划及成功工具结果一起进入 Lesson 12 的上下文管理器。修正次数与总模型决策次数分别受限。模型 API 错误、无效计划协议和必要状态超出上下文预算不会被自动重试。

## 模块与目录

- `app/feedback/models.py`：记录反馈类型、说明和修正序号，并定义修正预算异常。
- `app/feedback/checker.py`：确定性验证 final 的来源集合与已执行工具一致。
- `app/planning/engine.py`：将可恢复工具错误或 final 检查结果反馈给模型，并限制修正次数。
- `app/context/agent_context.py`：在压缩时保留反馈以及 Lesson 12 的目标、计划和工具观察。
- `main.py`：显示每条反馈、修正次数、上下文压缩统计和成功摘要。

## 运行和测试

```bash
cd lessons/lesson-13-agent-feedback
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

## 过程日志

Agent 每次请求前都会通过 stdout 逐条显示实际待发上下文（role、消息顺序和正文），并在事件发生时显示动作解析、工具调用/结果、反馈及其进入下一请求的内容；这些 `[流程]` 事件会立即 flush，不依赖 `LLM_LOG_LEVEL`。TTY 中使用洋红色，重定向输出为纯文本。默认 `INFO` 还记录记忆、检索来源和摘要写回；设置 `LLM_LOG_LEVEL=DEBUG` 会额外显示 ModelClient 的供应商请求/响应 payload，并遮盖 API Key。

实时上下文可能包含用户输入、记忆事实、检索文档、工具数据和上一轮 assistant 消息，仅用于当前终端教学观察，不写入新的日志文件；请勿在不适合显示这些数据的环境中运行。

## 使用步骤与预期结果

1. 启动程序并输入用户 ID。
2. 输入 `/plan Find the shipping status for ORD-1001`。若模型提出未注册工具，应用应显示 `tool_error` 反馈；模型可据此改为 `lookup_order`，再返回订单事实。
3. 如果 final 未引用已执行工具，检查器会指出缺少来源；Agent 可修订 final。只有检查通过后，摘要才进入当前 Session。

代表性交互（模型可能首次就选对工具；可恢复错误路径由离线测试稳定模拟）：

```text
[<session-id>] > /plan Find the shipping status for ORD-1001
[流程] 第 1 次 LLM 上下文组装完成，消息数=...
[流程] 第 1 次 LLM 上下文消息[...] role=system content="...instructions... tools..."
[流程] 第 1 次 LLM 上下文消息[...] role=user content="Find the shipping status for ORD-1001"
[流程] 第 1 次 LLM 请求开始，当前上下文消息数=...
[流程] LLM 响应解析为计划：goal=...；下一工具=lookup_order_typo，arguments=...
[流程] 调用工具 lookup_order_typo，入参=...
[流程] 工具执行失败，将错误反馈给下一次 LLM：unknown tool: lookup_order_typo
[流程] 第 2 次 LLM 上下文消息[...] role=assistant content="...previous plan..."
[流程] 第 2 次 LLM 上下文消息[...] role=user content="...tool_error feedback..."
[流程] 第 2 次 LLM 请求开始，当前上下文消息数=...
[流程] LLM 响应解析为计划：goal=...；下一工具=lookup_order，arguments=...
[流程] 调用工具 lookup_order，入参=...
Agent planning steps: 3
Correction attempts: 1
Summary: Order ORD-1001 is in transit.
Sources: lookup_order
[<session-id>] > /quit
```

示例省略了较长消息正文；真实运行会逐条显示完整待发上下文。每条阶段输出都发生在下一模型调用之前，而不是任务完成后的轨迹回放。

可观察验收点是：反馈包含失败原因、后续请求收到反馈、修正尝试数增加，且不通过检查的结果不会被保存。超过修正或总决策上限时 Agent 明确停止。

## 课程中的承上启下

本课继承 Lesson 11 的计划/重规划和 Lesson 12 的上下文压缩；与 Lesson 12 只保留并整理状态相比，本课让错误或验收失败改变当前行动，并在输出前做确定性检查。每个反馈只作用于当前任务，不会自动变成长期经验。

当前修正结果在任务结束后不会沉淀为可复用经验；Lesson 14 将从已验证轨迹中提炼经验或技能，让相似任务受益。

## 本课边界

本课只处理本地工具注册表可诊断的工具错误和来源集合检查，不做语义正确性评估、网络重试、模型 API 异常重试、无限循环或长期经验更新。来源检查是可离线测试的教学验收规则，不等价于完整事实核查。