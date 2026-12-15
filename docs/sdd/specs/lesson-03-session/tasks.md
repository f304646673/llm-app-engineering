# Lesson 03 任务清单

状态：已验证

## 实现

- [x] 复制 Lesson 02 应用模块和测试，不修改其行为。
- [x] 添加 Session 模型和内存版 SessionStore。
- [x] 将 Lesson 02 的上下文构造和 LLM 调用整合进交互式 Session CLI。
- [x] 添加 Session 生命周期单测和前台启动脚本。
- [x] 从 Lesson 02 同步完整彩色 LLM 日志实现和日志测试。
- [x] 更新 README，说明本课继承的对话流程和 Session 对调用的关联。
- [x] 添加模块演进、Session/Memory 边界和继承数据契约说明，并从 README 链接。
- [x] 添加 mock LLM 集成测试，覆盖并行会话路由、单独关闭和退出清理。
- [x] 更新 README 与设计说明，展示 Session 的实际可观察作用。

## 补充任务：统一流程日志

- [x] 继承 Lesson 02 的 `app/console.py` 并在 ModelClient 边界实时展示当前 Session 的实际上下文和响应。
- [x] 集成测试验证切换 Session 后日志与请求内容一致，并覆盖顺序、TTY 颜色/flush、非 TTY 无 ANSI、凭据不泄露。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- `.venv/bin/python -m unittest discover -s tests -v`：通过，14 项测试。
- `bash -n run.sh`：通过。
- 集成测试验证并行 Session 路由、关闭隔离、错误后重试和退出清理；LLM 请求复用 Lesson 02 ContextBuilder，Session ID 未进入消息。
- 追加流程日志验证：`PYTHONPATH=. /usr/bin/python3 -m unittest discover -s tests -q` 通过，16 项；`bash -n run.sh`、`test -x run.sh` 通过。