# Lesson 02 任务清单

状态：已验证

## 实现

- [x] 复制 Lesson 01 应用模块和测试，不修改其行为。
- [x] 添加 ContextBuilder 和上下文感知的 CLI 入口。
- [x] 添加 ContextBuilder 离线测试和课程 README。
- [x] 添加会加载共享本地配置的前台启动脚本。
- [x] 同步 Lesson 01 的 LLM 分级日志能力和 CLI 日志级别配置。
- [x] 增加完整日志正文、颜色标识与凭据遮盖测试并更新 README。
- [x] 添加本课模块增量、数据契约和协议边界说明，并从 README 链接。
- [x] 增加中文长回复 system 指令，并通过离线测试验证其进入请求上下文。
- [x] 更新 README 与设计说明，区分提示要求和程序端长度校验。

## 补充任务：统一流程日志

- [x] 从 Lesson 01 继承并同步 `app/console.py`，在 ModelClient 边界输出 ContextBuilder 实际组装的消息与模型返回。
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