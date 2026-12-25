# Lesson 00 任务清单

状态：已验证

## 实现

- [x] 添加基于环境变量的配置和最小模型客户端。
- [x] 添加单次调用 CLI 和可执行前台启动脚本。
- [x] 添加 mock 离线测试和使用说明。
- [x] 为模型调用添加 INFO 级完整交互日志、颜色区分和凭据遮盖。
- [x] 在 CLI 配置日志级别并更新使用文档。
- [x] 添加完整正文、颜色标记和 API Key 不泄露的离线测试。
- [x] 添加模型请求/响应接口和模块职责说明，并从 README 链接。

## 补充任务：统一流程日志

- [x] 新增可供后续 Lesson 继承的 `app/console.py`，提供 TTY/非 TTY 感知的实时流程输出。
- [x] 在 ModelClient 调用边界按顺序展示实际待发 role/content，响应文本返回后即时展示；传输 payload 不再作为 INFO 流程日志。
- [x] 更新离线测试，覆盖顺序、内容、TTY 颜色与 flush、非 TTY 无 ANSI、凭据不泄露。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- `.venv/bin/python -m unittest discover -s tests -v`：通过，4 项测试。
- `bash -n run.sh`：通过。
- 通过 `run.sh` 执行真实 API 冒烟测试：按要求返回 `API_OK`。
- `.venv/bin/python -m unittest discover -s tests -v`：通过，5 项测试。
- 流程日志实时显示实际上下文和抽取后的模型文本；TTY 着色/flush、非 TTY 无 ANSI，API Key 已遮盖，不输出供应商 envelope。
- 追加流程日志验证：`PYTHONPATH=. /usr/bin/python3 -m unittest discover -s tests -q` 通过，8 项；`bash -n run.sh`、`test -x run.sh` 通过。

## 补充任务：博客课程讲解

- [x] 新增 `lessons/lesson-00-minimal-call/COURSE_GUIDE.md`，介绍最小调用流程、核心数据结构和关键代码。
- [x] 明确本课没有父课，是 Agent 核心主线的基线，并说明从最小模型调用开始的理由。
- [x] 使用准确表达本课核心主题的文章标题，对照入口和模型客户端核实文档片段，运行 `git diff --check`。
- [x] 在请求结构示例中注释标明模型配置项和用户自定义输入。
- [x] 根据审阅意见改为面向零基础的口语化说明，重点解释一次网络调用中的请求体与返回体。
- [x] 解释请求和返回中的 `role` 含义差异，并说明常见 `finish_reason` 值及其含义。

## 补充验证记录

- `git diff --check`：通过。
- 文档诊断：`COURSE_GUIDE.md` 无错误；入口调用与客户端请求体片段和源码一致。
- 未运行本课单元测试：本次只新增说明文档及 SDD 记录，没有修改运行代码。
- 本轮审阅修改后再次运行 `git diff --check`，通过；文档和 SDD 文件诊断均无错误；请求体与返回体说明和 `ModelClient` 实际字段一致。