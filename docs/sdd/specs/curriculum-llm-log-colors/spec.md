# 功能规格：curriculum-llm-log-colors

状态：已验证

## 问题

课程快照只展示消息上下文或提取后的模型 content，没有展示实际 HTTP 请求 JSON 与完整 HTTP 响应 JSON；因此看不到模型名、完整请求字段以及供应商返回体中的其他字段。

## 用户场景

作为课程学习者，我需要在每次模型交互时检查实际发送的完整 JSON 请求体和收到的完整 JSON 返回体，并从终端日志颜色识别两者，以便理解模型调用契约、响应元数据和后续流程。

## 目标

- 统一修复全部已实现课程 Lesson 00–07、10–14。
- 每次模型调用前输出实际发送的完整 HTTP JSON 请求体，包括模型名、完整消息序列及任何额外请求字段。
- 收到响应后立即输出完整 HTTP JSON 返回体，包括供应商 envelope 中的全部字段；保留单独输出归一正文的能力。
- 请求体和返回体采用不同颜色，工具和其他执行事件维持独立流程日志。
- Python `logging` 的 INFO 级记录在 TTY 上统一使用与流程日志不同的蓝色。

## 非目标

- 不改变模型请求协议、提示内容、Agent 决策、工具行为或模型响应解析。
- 不在非 TTY 输出 ANSI 颜色控制码。
- 不将敏感上下文写入额外文件或异步日志。
- 不输出 Authorization 认证头；请求/响应 body 内出现的 API Key 必须遮盖。

## 功能要求

- **FR-1：** 实际请求发送前，以缩进 JSON 输出完整请求 body，字段必须与序列化发送的对象一致，包括 `model` 和有序 `messages`。
- **FR-2：** 收到响应后，以缩进 JSON 输出完整响应 body，不省略供应商 envelope 字段；无法解析为 JSON 时输出原始 body 文本。
- **FR-3：** TTY 请求体/上下文使用青色 `[LLM请求体]` / `[LLM上下文]`，返回体/归一文本使用绿色 `[LLM返回体]` / `[LLM响应]`，普通 Agent/工具事件使用洋红色 `[流程]`。
- **FR-4：** 每条日志在发生时输出并 flush；非 TTY 保留类别标签与正文，但不含 ANSI 控制码。
- **FR-5：** Authorization header 不打印；请求或响应 body 中出现 API Key 时遮盖；模型错误响应 body 也实时打印且遵循遮盖规则。
- **FR-6：** 核心 Agent 课在下一轮请求前展示该轮的实际完整请求体，使计划、历史和工具观察如何影响请求可见。
- **FR-7：** 所有纳入范围课程的 INFO 级 Python 日志在 TTY 上使用统一蓝色；非 TTY 不输出 ANSI，并保留现有日志内容与级别。

## 验收标准

- **AC-1：** 对 00–04、10–14 的 ModelClient mock 测试验证实际请求 body 在网络调用前完整打印，完整响应 body 在收到后打印，TTY 使用不同颜色。
- **AC-2：** 对 05–07 测试验证 Agent 请求 body 包含实际上下文、ModelClient 返回体包含完整响应 JSON，且和流程事件次序正确。
- **AC-3：** 每课验证非 TTY 输出无 ANSI、完整字段与输出顺序正确、逐条 flush，Authorization/API Key 不泄漏。
- **AC-4：** HTTP 非 2xx 和无效 JSON 响应也能打印返回 body；有效 JSON 响应不遗漏 envelope 字段。
- **AC-5：** 所有 13 门课程的离线测试通过；课程外不发生网络请求。
- **AC-6：** 13 门课程的入口配置 INFO 日志使用相同颜色格式器；TTY 输出为蓝色，非 TTY 输出无 ANSI，且 INFO 日志正文与输出流不变。

## 约束

- 仅在各 Lesson 自己的 `app/console.py`、`ModelClient` 和 Agent 执行边界修改，保持快照独立，不引入跨 Lesson 运行时导入。
- 遵循 `docs/sdd/constitution.md` 中日志颜色、凭据遮盖和实时输出约定。

## 验证方式

- 在每课目录运行 `PYTHONPATH=. python3 -m unittest discover -s tests -v`，或使用该课 `.venv/bin/python`。
- 聚焦验证每课 `tests/test_model.py`；05–07 另运行 Agent 执行/规划测试。
- 对所有被修改文件运行 `git diff --check`。

## 验证记录

- 13 门课程均使用各自 `.venv/bin/python -m unittest discover -s tests -q` 通过，共 293 项测试。
- Lesson 00 模型测试覆盖 HTTP 错误 body 的凭据遮盖、无效 JSON 原文输出及请求/返回体颜色顺序。
- 每课模型测试验证请求体/响应体输出；其余 Agent、Session、Memory、RAG 和 Workflow 离线测试均通过。
- INFO 日志颜色更新后，13 门课程均使用各自 `.venv/bin/python -m unittest discover -s tests -q` 通过，共 306 项测试。
- 每课新增测试确认 INFO 在 TTY 上使用统一蓝色、非 TTY 无 ANSI；13 个入口均调用本课 `configure_logging()`。
- 13 个入口均通过 `.venv/bin/python -m py_compile main.py`。