# Lesson 13 模块增量与接口说明

## 相较 Lesson 12 新增的需求

Lesson 12 管理当前任务上下文，但工具错误或 final 不符合已知验收条件时，Agent 仍不能改变行动。本课增加当前任务内的反馈回路和有上限的修正。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| Lesson 12 `app/planning/`、`app/context/` 和应用模块 | 独立复制保留 | 延续重规划、上下文压缩、Session/Memory 及前课行为 |
| `app/feedback/models.py` | 新增 `AgentFeedback` 与 `CorrectionLimitError` | 表达失败类型、反馈说明和修正序号 |
| `app/feedback/checker.py` | 新增 `FinalResponseChecker` | 检查 final 来源与成功执行工具是否一致 |
| `app/planning/engine.py` | 捕获可恢复工具错误并检查 final | 将错误作为新观察反馈给模型，限制修正次数 |
| `app/context/agent_context.py` | 压缩状态增加 feedback 字段 | 上下文压缩后仍能保留本任务尚需处理的反馈 |
| `tests/test_feedback.py` | 新增 | 覆盖工具失败修正、final 来源修正、上限和 CLI 展示 |
| `main.py`、`app/loop/`、`app/planning/`、`app/tools/` | 增加 INFO 阶段事件；模型完整 payload 降至 DEBUG | 可追踪上下文来源、模型动作解析、工具入参/结果和记忆读写，不改变用户答复协议 |

## 数据契约

`AgentFeedback` 由 `kind`、`message` 和 `attempt` 构成。工具执行抛出 `ToolExecutionError` 时，Agent 将模型原动作和 `Execution feedback` 消息加入后续请求；模型可重新提出计划。Model API 异常和动作协议解析失败不被捕获为可恢复反馈。

`FinalResponseChecker` 对成功执行的工具名称集合与 `SupportResponse.sources` 集合做精确比较；缺少真实来源或声明未执行工具都会拒绝 final，并生成可反馈的错误。检查通过后才返回最终结果并由 CLI 写入 Session。修正上限默认 2 次，可为 0；总模型决策上限仍独立生效。

上下文管理器压缩时保留 `feedback`、`goal`、`current_plan` 和 `verified_observations`。`PlanningRunResult` 汇总修正轨迹与次数，CLI 输出仅在运行成功后展示最终摘要。

运行日志在 INFO 记录阶段与代表性数据；LLM 请求和响应正文只在 DEBUG 记录，且先遮盖 API Key。记忆、输入和工具数据可能出现在本机日志，因此该日志面向本地调试和教学观察，不应直接转发到公开日志系统。

## 协议边界与局限

反馈只代表当前任务的执行/验收观察，不自动进入长期 Memory。来源集合检查能发现引用缺失和伪造工具名，但不能证明自然语言摘要语义正确。工具错误必须能由应用以 `ToolExecutionError` 诊断；模型服务网络错误、无效 JSON 等非恢复性错误直接返回。所有修正受次数限制，不执行盲目网络重试。