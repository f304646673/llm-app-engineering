# Lesson 07 模块增量与接口说明

## 唯一代码起点

唯一直接父课为 Lesson 05：`lessons/lesson-05-agent-planning`。本课独立保留完成规划任务所需的模块，不从其他 Lesson 导入源码；Lesson 06 的压缩能力不作为代码或数据契约依赖。

## 模块演进

| 模块 | 演进 | 职责与解决的问题 |
| --- | --- | --- |
| `app/planning/` | 延续 Lesson 05 | 维持有限规划、重规划和工具观察流程；执行错误可转为反馈，而非直接中止。 |
| `app/context/` | 延续 Lesson 05 | 使用 ContextBuilder 组装初始请求；不包含 AgentContextManager 或压缩状态。 |
| `app/model/`、`app/output/`、`app/tools/`、`app/console.py` | 选择性延续 | 复用模型客户端、final 契约、工具白名单和实时流程输出。 |
| `app/feedback/models.py` | 新增 | 定义反馈类型、错误说明、修正序号和修正上限异常。 |
| `app/feedback/checker.py` | 新增 | 确定性比较 final 来源与本任务成功执行过的工具。 |
| `app/planning/engine.py` | 增强 | 将可诊断工具错误或 final 检查失败放入下一请求，并执行修正预算限制。 |
| `main.py` | 精简 | 运行单条任务并展示检查通过后的结果；不维护 Session 或跨任务状态。 |
| `tests/test_feedback.py` | 新增/调整 | 离线验证工具错误修正、final 来源修正、修正边界及 CLI 可观察行为。 |

## 数据契约

`AgentFeedback` 保存 `kind`、`message` 和 `attempt`。工具调用抛出 `ToolExecutionError` 时，Agent 将模型动作和 `Execution feedback` 消息加入后续上下文；final 来源检查失败时，同样反馈缺项或多余来源。`PlanningRunResult` 包含最终响应、计划、成功工具轨迹、模型决策步数和反馈轨迹。

`FinalResponseChecker` 对成功执行工具名称与 `SupportResponse.sources` 做精确集合检查。检查通过后才返回结果；不通过的 final 不作为成功摘要展示。反馈上限默认 2，可为 0；模型决策次数仍由独立的 `max_steps` 控制。

## 模型供应商协议边界

`ModelClient` 仍负责模型服务调用；规划 JSON 和 final JSON 由本地解析器校验，工具由 `ToolRegistry` 白名单分派。反馈机制仅处理应用能够诊断的工具错误和本地 final 来源检查失败。模型服务/API 错误和无效协议直接失败，不执行供应商层重试或盲目重复请求。任务消息完整保留；模型决策和反馈次数受限，本课不执行上下文预算检查或压缩。

## 局限与非目标

来源检查只能确认 final 引用了本任务实际使用的工具，不能验证自然语言摘要是否忠实于工具结果。反馈不沉淀为跨任务记忆；本课不包含 Session、Memory、RAG、Workflow、网络重试或语义事实核查。后续 Lesson 15 再从已验证轨迹中提炼可复用经验。