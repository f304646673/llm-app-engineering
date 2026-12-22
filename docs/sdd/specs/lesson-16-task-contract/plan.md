# 实施计划：lesson-16-task-contract

## 起点

- 课程定位：扩展：任务定义。
- 唯一代码父课：Lesson 05。
- 选择理由：Lesson 05 已有开放任务规划循环，任务契约应成为它之前的输入，而不是复制完整 Agent 扩展。
- 可选接口依赖：Lesson 07 的“结果需由确定性条件验证”概念，不复制源码；Lesson 15 经验不是必需条件。
- 保持接口：`PlanningAgent.run(client, messages, registry)`、订单工具和结构化 final 契约。
- 选择性复制：模型、上下文、规划、工具、输出、日志及相关测试；不带 Session、Memory、Workflow 或压缩状态。

## 设计

- 扩展 `app/task/contract.py`：定义严格 intake JSON 协议、任务契约结构和有界澄清协调器。intake 使用模型而非预置正则/问题模板，从用户请求和工具能力描述推断缺失信息并生成问题。
- 在 `main.py` 复用同一 `ModelClient`，先完成 intake/澄清；只在收到通过校验的 `ready` 契约后调用父课 `PlanningAgent`。`unsupported`、协议错误、空回答和澄清轮数耗尽均不进入规划。
- 契约里的业务不变量（不得虚构工具事实、来源必须匹配成功执行工具）由应用代码固定；模型负责目标、已知信息、必要工具和显式假设。
- intake 每轮通过继承的上下文和模型日志边界展示实际消息；澄清问句及回答按顺序追加，不把模型生成的问句硬编码为模板。
- 使用离线 mock 测试验证模型输入输出、动态追问、后续请求上下文、严格拒绝无效 intake 和规划调用门控。

## 增量演进

只从 Lesson 05 复制当前完整用户流程所需模块。Lesson 07 的成功条件只是契约字段的设计参考；不从 Lesson 07 或 Lesson 15 复制代码。

## 通用流程日志

- 沿用 Lesson 05 的 `app/console.py`、ModelClient 和工具边界。
- 工具描述是模型判断任务必需输入的能力依据；模型 intake 只能选择注册工具，程序校验工具名与结构。
- intake 可以先于澄清调用模型；完整契约未通过校验前不启动 PlanningAgent。
- intake 及 planning 共用 ModelClient，并通过现有 ModelClient/console 输出每一次实际请求和响应。

## 风险与决定

- 本课动态理解能力来自 LLM；可靠性边界来自严格 JSON 协议、注册工具目录、应用固定约束及有界澄清循环，不声称模型能无误识别任意领域信息。
- 每轮只问一个最关键缺失项，避免把澄清变成固定表单；可从工具结果获取的信息不应反问用户。
- 稳定约束和成功条件由业务代码定义；不允许模型自行放宽验收标准。

## 验证计划

- 离线 unittest 覆盖纯契约和 main 集成。
- `bash -n run.sh`、`test -x run.sh`。
- mock intake 和 planning，断言 intake 有工具能力上下文、澄清答案进入后续 intake、规划器只在 ready 后调用且首个规划请求含完整契约。
- 覆盖 ready 直通、clarify 多轮、unsupported、畸形响应、未知工具、空答案及轮数上限。

## 验证结果

- Lesson 16 全套离线测试：39 项通过，包含动态 intake 多轮、字段来源校验、工具白名单及 Lesson 05 规划回归。
- 修改的 Python 文件：`get_errors` 未发现错误；`bash -n run.sh`、`test -x run.sh`、忽略规则和 `git diff --check` 均通过。
- 未调用真实模型 API。