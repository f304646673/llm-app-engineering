# Lesson 26 设计笔记

## 起点与范围

唯一直接代码父课：Lesson 07 基于反馈的 Agent 自我修正。选择性承接 ContextBuilder、规划/反馈流程和来源检查，不承接 Lesson 06 的 AgentContextManager、字符预算或压缩状态。它能处理工具失败和来源不匹配，但没有独立自然语言质量检查。本课只增加一个独立 evaluator 与有界修订循环，不从其他课程复制评估器或数据集。

## 新增模块与职责

- `app/evaluation/engine.py`：`EvaluationResult.parse` 强制 `{passed: bool, findings: string[]}` 契约；`Evaluator` 构造仅含任务、草稿和证据的独立上下文；`EvaluatorFeedbackLoop` 将失败意见交回生成客户端、记录每轮草稿/评估，并限制修订预算。
- `main.py`：先运行继承的 PlanningAgent/工具查询，再从实际工具观察生成 evidence，最后把已结构校验的 `SupportResponse` 交给 evaluator loop。`--demo` 使用本地客户端响应，无网络。

## 数据契约

评估失败必须有至少一个非空 finding，通过结果必须 findings 为空。每条 `EvaluationRecord` 关联迭代号、被评估草稿和评估结果。失败意见不允许 evaluator 直接改草稿；生成器下一轮必须收到这些意见。修订 JSON 使用 Lesson 07 的 `parse_response`，评估通过后再用 `FinalResponseChecker` 对照成功执行的工具名。

耗尽结果为 `status=exhausted`、`response=None`，保留最后一轮意见，调用方不能误当作成功答复。`max_revisions=0` 表示首稿只评估一次，不发起修订。

## 模型供应商协议边界

生成器与 evaluator 各自持有 ModelClient 实例与不同消息上下文；供应商仍是父课兼容 Chat Completions 协议，内部统一通过 `complete(messages)` 文本接口调用。HTTP 请求/响应完整 body、TTY 配色、flush 与脱敏继续由继承的 `app/model/client.py`、`app/console.py` 负责；本模块只记录评估阶段事件，不打印凭据，也不在结尾重放轨迹。

## 刻意保留的限制

- rubric 仅要求覆盖任务、显式要求和给定证据；没有领域真值或客观评估保证。
- evaluator 仍是 LLM，可能漏检或误报；不覆盖统计评测和模型校准。
- 评估通过后来源检查失败会直接阻止完成，不额外消耗 evaluator 修订预算。
- 只保留当前运行内的评估历史，不做跨任务经验记忆或持久评测报告。
