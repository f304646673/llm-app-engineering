# 功能规格：lesson-02-structured-output

状态：已验证

## 问题

Lesson 01 已能把角色指令、背景和用户输入组成模型消息，但返回内容仍是任意文本；下游代码无法稳定读取固定字段。

## 用户场景

作为客服应用开发者，我需要模型返回可校验的分类、摘要和来源字段，以便程序可靠展示结果。

## 目标

- 新增 JSON 结构化响应解析与标准库字段校验。
- 在 Lesson 01 的一次请求流程上要求模型给出固定结构，并向用户展示已解析字段。
- 用离线测试说明有效结果通过、无效结果拒绝。

## 非目标

- 不引入 Pydantic、JSON Schema、厂商专用 response_format 或自动修复模型输出。
- 不增加 Session、Memory、RAG、工具调用或多轮对话。

## 功能要求

- **FR-1：** 响应对象必须恰有 `category`、`summary`、`sources` 字段；前两者是非空字符串，sources 是字符串数组。
- **FR-2：** JSON 语法错误、缺失/多余字段或错误字段类型均产生可识别的 OutputValidationError。
- **FR-3：** 主流程继承 Lesson 01 的 ContextBuilder 和 ModelClient，只请求一次并展示解析后的字段。
- **FR-4：** 解析失败时显示可诊断错误并以失败状态退出，不把无效内容展示为成功答案。

## 验收标准

- **AC-1：** 有效 JSON 被解析为稳定的数据对象，并展示 category、summary、sources。
- **AC-2：** JSON 非法、字段缺失、字段多余或类型不符均被拒绝。
- **AC-3：** 请求消息保留 Lesson 01 的角色、背景和用户输入，并额外包含 JSON 输出要求。
- **AC-4：** mock 模型的离线集成测试覆盖成功展示和无效响应失败；不需要 API Key。
- **AC-5：** Lesson 01 的 Context、ModelClient 和流程日志回归测试继续通过。
- **AC-6：** 新增 `lessons/lesson-02-structured-output/COURSE_GUIDE.md`，以适度口语化中文讲解请求到校验结果的核心流程；按 Lesson 01 讲解文档的结构，包含实际运行输入、用注释区分程序预设与用户自定义内容的请求消息、稍完整的模型返回结构并标出核心字段、解析后的数据对象、终端输出、关键代码和总结，不单独设置代码起点选择理由或课程边界章节。
- **AC-7：** 课程讲解文档的标题准确表达 Lesson 02 的核心主题，不使用无法体现本课内容的通用系列名；代码片段与实现一致，并区分提示词约定和程序端校验。
- **AC-8：** 讲解请求中 `system/user` 与返回中 `assistant` 的角色区别；解释响应示例当前 `finish_reason` 值的含义，并链接 Lesson 00 的详细说明及注明供应商差异。

## 约束

- 标准库 `json` 实现；消息仍遵循 role/content，ModelClient 仍返回字符串。
- 唯一代码父课为 Lesson 01；仅保留其 config、console、context、model 接口并新增 `app/output/`。
- 运行时不导入其他 Lesson 源码，不携带 Session、Memory、RAG 或工具模块。

## 失败场景

- 无效 JSON 或 schema 不匹配时输出错误并返回非零退出码；不调用持久化或重试流程。
- 模型网络错误沿用 Lesson 01 的 ModelAPIError 行为。

## 依赖与待确认问题

- 无外部依赖；`sources` 为列表，允许空列表，表示本课没有引入外部来源。

## 通用实时流程日志

- **FR-LOG：** 沿用 Lesson 01 的通用日志模块，在结构化输出约束和完整上下文准备后、模型调用前逐条显示真实消息；收到模型文本后、解析之前展示返回内容。
- **AC-LOG：** 离线流程测试验证上下文/响应的同步顺序与实际 parser 输入一致；TTY 颜色/flush、非 TTY 无 ANSI、API Key 不泄漏。

## 验证方式

- 离线测试：`.venv/bin/python -m unittest discover -s tests -v`。
- 运行检查：`bash -n run.sh`、`test -x run.sh`；mock 输入有效和无效结构化响应。