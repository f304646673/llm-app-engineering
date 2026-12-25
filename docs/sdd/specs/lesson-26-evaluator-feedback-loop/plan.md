# 实施计划：lesson-26-evaluator-feedback-loop

## 起点

- 课程定位（主线/扩展）：扩展：独立评估。
- `LESSONS.md` 中登记的代码起点：Lesson 07 基于反馈的 Agent 自我修正。
- 唯一直接演化父课：Lesson 07。
- 选择该起点的理由：它已有模型循环、反馈传递和最终输出检查；本课把程序错误反馈与独立语义评估清晰区分。
- 必须保持的接口/模块及其来源：ModelClient、ContextBuilder、反馈模型、有限修订边界、最终输出检查、`app/console.py`；不复制 AgentContextManager。
- 选择性复制/不引入的模块：仅复制实现完整生成/评估/修订流程所需模块；不引入 Lesson 15 经验存储或其他课程的评测实现。

## 设计

- 新增模块：Evaluator protocol/结果 schema、评估-修订编排器、固定 rubric。
- 入口和用户流程：建立任务与证据→生成首稿→独立评估→pass 则本地校验并完成，fail 则反馈给生成器修订→受限重试→通过或 exhausted。
- 数据流：`EvaluationRequest(task, draft, evidence)`→`EvaluationResult(passed, findings)`；revision request 显式含原任务、草稿和最新 findings。
- 配置与依赖：复用父课模型配置；新增最大修订次数为正整数配置；不加第三方依赖。

## 增量演进

只从移除上下文压缩后的 Lesson 07 选择性复制模型、ContextBuilder、输出校验与日志基础。保留既有模型供应商协议边界，不在 evaluator 内调用工具或修改 draft。新增独立评估接口与 orchestrator；不从 Lesson 05/19 等课程复制规划/评测源代码，也不运行时导入其他 Lesson。

## 通用流程日志

- 沿用 Lesson 07 `app/console.py` 和 ModelClient 的请求/响应日志。
- 明确区分 `draft_generation`、`evaluation`、`revision` 流程事件，按实际调用顺序逐条 flush；不在结束时回放轨迹。
- 每个调用均记录实际 HTTP 请求体和完整供应商返回体；敏感值脱敏。使用 mock 验证 TTY/非 TTY、颜色、flush、顺序及无密钥输出。

## 风险与决定

- 评估意见是模型生成的建议，不是客观事实；rubric 聚焦任务明确要求和已有证据。
- 通过状态仍需本地校验，避免 evaluator 可替代确定性约束。
- 最大修订次数统计为修订调用次数，不把首次草稿计作修订。

## 验证计划

- 针对性测试命令：`.venv/bin/python -m unittest discover -s tests -v`。
- 启动检查：`bash -n run.sh`、`./run.sh --demo`，确认 demo 全程不访问网络。
- 父课回归：`lessons/lesson-07-agent-feedback/.venv/bin/python -m unittest discover -s lessons/lesson-07-agent-feedback/tests -v`。
