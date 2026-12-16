# 功能规格：lesson-03-function-calling

状态：已验证

## 问题

Lesson 02 能解析模型输出，但模型仍无法查询实时业务数据；订单状态不能靠产品文档或模型猜测。

## 用户场景

作为客服用户，我希望询问订单状态时由应用调用明确的业务函数，并让模型根据函数结果作答。

## 目标

- 定义可校验的工具调用请求和应用侧工具注册表。
- 在单次用户请求中最多执行一个本地订单查询工具，并把结果交回模型。
- 复用 Lesson 02 的结构化最终响应、ContextBuilder、ModelClient 和流程日志。

## 非目标

- 不实现多工具循环、自动规划、远程工具服务或真实订单系统。
- 不增加 Session、Memory 或 RAG；本课只处理当前请求中的一次工具往返。
- 不使用 `eval` 或执行模型生成的代码。
- 不绑定厂商原生 function-calling API；工具意图通过文本 JSON 协议传递。

## 功能要求

- **FR-1：** 模型工具请求使用 JSON：`{"type":"tool_call","name":"lookup_order","arguments":{"order_id":"..."}}`；最终答复使用 Lesson 02 的字段并带 `type: final`。
- **FR-2：** 仅允许注册工具及其明确参数；未知工具、非法 JSON、缺字段和错误类型产生可诊断错误，不执行工具。
- **FR-3：** 工具最多执行一次；执行结果以消息追加到上下文，再请求模型生成最终结构化答复。
- **FR-4：** 最终答复通过 Lesson 02 parser 校验后展示，不持久化当前请求。
- **FR-5：** 工具或输出失败时显示可诊断错误并返回失败状态。

## 验收标准

- **AC-1：** 给定有效订单查询请求，工具只执行一次，模型第二次请求包含工具结果。
- **AC-2：** 最终 category、summary、sources 被显示，父课直接 final 响应仍只需一次模型调用。
- **AC-3：** 未知工具、无效参数、模型异常或无效最终 JSON 不会执行任意代码。
- **AC-4：** 工具协议、分发及集成流程由离线 mock 测试覆盖，不需要 API Key；不要求 Session、Memory 或 RAG。

## 约束

- Python 标准库实现工具协议与本地 fixture。
- 唯一代码父课为 Lesson 02；保留 config、console、context、model 和 output，新增 tools；不携带 Session、Memory 或 RAG。
- ModelClient 仍接收 role/content 并返回字符串，不从其他 Lesson 运行时导入源码。
- README 包含命令、交互、可能结果、设计原因，以及承接 Lesson 02、引出 Lesson 04 的说明。

## 失败场景

- 模型请求不是有效工具 JSON、工具不存在、订单号非法或最终答复 schema 无效时，应输出可读错误并停止当前请求。

## 依赖与待确认问题

- 无外部依赖；工具数据使用代码内只读示例记录。

## 通用实时流程日志

- **FR-LOG：** 沿用前课通用日志模块，在 ModelClient 边界输出实际请求上下文和响应，在 ToolRegistry 执行边界输出工具名、参数、结果或失败原因。
- **AC-LOG：** 离线测试验证上下文先于模型调用，工具调用/结果先于后续模型请求，失败也可见；TTY 颜色/flush、非 TTY 无 ANSI、凭据不泄漏。

## 验证方式

- 离线测试：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 运行检查：`bash -n run.sh`、`test -x run.sh`；mock 检查直接 final 与一次工具往返。