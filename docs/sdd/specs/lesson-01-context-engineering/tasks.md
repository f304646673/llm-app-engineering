# Lesson 01 任务清单

状态：已验证

## 实现

- [x] 复制 Lesson 00 应用模块和测试，不修改其行为。
- [x] 添加 ContextBuilder 和上下文感知的 CLI 入口。
- [x] 添加 ContextBuilder 离线测试和课程 README。
- [x] 添加会加载共享本地配置的前台启动脚本。
- [x] 同步 Lesson 00 的 LLM 分级日志能力和 CLI 日志级别配置。
- [x] 增加完整日志正文、颜色标识与凭据遮盖测试并更新 README。
- [x] 添加本课模块增量、数据契约和协议边界说明，并从 README 链接。
- [x] 增加中文长回复 system 指令，并通过离线测试验证其进入请求上下文。
- [x] 更新 README 与设计说明，区分提示要求和程序端长度校验。

## 补充任务：统一流程日志

- [x] 从 Lesson 00 继承并同步 `app/console.py`，在 ModelClient 边界输出 ContextBuilder 实际组装的消息与模型返回。
- [x] 将旧的 INFO 完整供应商 payload 断言改为流程上下文/响应契约；DEBUG 诊断如保留必须脱敏。
- [x] 更新离线测试，覆盖顺序、TTY 颜色与 flush、非 TTY 无 ANSI、凭据不泄露。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- `.venv/bin/python -m unittest discover -s tests -v`：通过，7 项测试。
- `bash -n run.sh`：通过。
- 通过 `run.sh` 执行真实 API 冒烟测试：按要求返回 `API_OK`。
- `.venv/bin/python -m unittest discover -s tests -v`：通过，8 项测试。
- 流程日志实时显示 ContextBuilder 实际消息与抽取后的模型文本；TTY 着色/flush、非 TTY 无 ANSI，API Key 已遮盖，不输出供应商 envelope。
- 追加流程日志验证：`PYTHONPATH=. /usr/bin/python3 -m unittest discover -s tests -q` 通过，11 项；`bash -n run.sh`、`test -x run.sh` 通过。
- `.venv/bin/python -m unittest tests.test_context -v`：通过，4 项测试。
- `.venv/bin/python -m unittest discover -s tests -v`：通过，9 项测试（含中文长回复 system 指令用例）。

## 补充任务：博客课程讲解

- [x] 新增 `lessons/lesson-01-context-engineering/COURSE_GUIDE.md`，介绍本课核心流程、消息数据结构和关键代码。
- [x] 使用准确表达本课核心主题的文章标题。
- [x] 对照本课入口与 `ContextBuilder` 核实文档代码片段，运行 `git diff --check`。
- [x] 根据审阅意见删除代码起点选择理由和课程边界章节，并在核心数据结构中加入实际运行输入及其对应消息内容。
- [x] 根据后续审阅补充模型输出的核心内容示例，并注明示例措辞并非固定输出。
- [x] 根据后续审阅展示稍完整的模型返回结构、标注 `choices[0].message.content` 核心字段，并新增总结章节。
- [x] 在请求消息示例中注释标明程序预设的 system 内容和用户自定义输入。
- [x] 解释请求中的 `system/user` 与返回中的 `assistant`，说明示例当前 `finish_reason` 值并链接 Lesson 00 详解。

## 补充验证记录

- `git diff --check`：通过。
- 文档诊断：`COURSE_GUIDE.md` 无错误；文档消息构造片段与 `app/context/builder.py` 一致。
- 未运行本课单元测试：本次只新增说明文档及 SDD 记录，没有修改运行代码。