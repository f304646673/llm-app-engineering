# Lesson 27 设计笔记

## 起点与范围

唯一直接代码父课：Lesson 03 Function calling / Tool use。该课已有从模型动作解析到白名单注册表的单次调用边界，最适合在工具执行前增加人类决定。Lesson 21 仅作为将来需要跨进程恢复时可参考的独立能力，不是本课的代码起点或接口依赖。

## 承接模块

- `app/context/`：构造 system/user 消息，并向模型提供注册表的工具描述。
- `app/model/`、`app/output/`：承接模型供应商 HTTP 协议边界、完整请求/响应日志和结构化最终答复校验。
- `app/tools/protocol.py`、`registry.py`、`runner.py`：解析动作、校验白名单参数、执行至多一次工具调用并将结果交给后续模型请求。
- `app/console.py`：为模型、工具和审核事件提供一致的实时流程日志。

## 新增模块与数据契约

- `app/review/approval.py`：`HumanReviewGate.decide(request, decision, modified_arguments)` 返回原提案、参数已替换的新提案或拒绝标记。只接受 `approve`、`modify`、`reject`；修改参数必须为 JSON object，并复制为 JSON 值，避免审核回调外部对象改变待执行调用。
- `app/tools/runner.py`：在解析出 `ToolCallRequest` 后调用 reviewer，再执行返回的同名请求。审核不能更换工具名；最终答复不触发 reviewer；拒绝通过 `ToolCallRejected` 中止当前请求。
- `main.py`：在同一个请求进程中收集输入和审核选择。审核状态仅保存在调用栈中，不写文件。

## 模型协议边界

外部模型仍通过承接的 `ModelClient` 发送 Chat Completions 风格请求，并在解析层转换成内部 `ToolCallRequest` 或 `SupportResponse`。审核 UI 接收内部工具请求，不依赖供应商特定字段；获准请求继续通过 `ToolRegistry` 校验后才执行。拒绝时不发送工具结果后的第二次模型请求。

## 刻意保留的限制

- 仅支持单次工具调用以及同步、进程内审核；不支持续行、checkpoint、任务队列或持久化。
- 修改只允许更换参数，不允许改工具名；工具白名单和 schema 仍由注册表控制。
- 不包含多人协作审批、审批策略、通知或外部工作流。
- `--demo` 使用固定模型响应；真实模型调用需显式启动默认入口。
