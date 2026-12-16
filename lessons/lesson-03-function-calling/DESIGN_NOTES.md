# Lesson 03 Tool Use 设计说明

## 唯一代码起点

本课从 Lesson 02 延续配置、ContextBuilder、ModelClient、console 和 SupportResponse parser。唯一新增的核心能力是一次应用侧工具调用；不复制 Session、Memory 或 RAG 模块。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| `app/context/`、`app/model/`、`app/console.py`、`app/output/` | 从 Lesson 02 延续 | 保留父课上下文、模型文本接口、日志与最终响应校验 |
| `app/tools/protocol.py` | 新增 `parse_model_action()` | 区分工具请求与最终答复，兼容 Lesson 02 直接最终 JSON |
| `app/tools/registry.py` | 新增 `ToolRegistry` | 只执行明确注册、参数通过校验的本地订单查询 |
| `app/tools/runner.py` | 新增 `complete_with_one_tool()` | 执行零次或一次工具调用，并回传结果 |
| `main.py` | 必要修改 | 加入工具描述并组合模型、工具和最终输出契约 |
| `tests/test_tools*.py` | 新增 | 覆盖工具请求、白名单、参数错误、结果回传和调用上限 |

## 数据契约

模型工具请求是 `{"type":"tool_call","name":"lookup_order","arguments":{"order_id":"ORD-1001"}}`。工具结果是 JSON 对象；订单不存在时返回 `found: false`。最终响应仍是 Lesson 02 的 `SupportResponse(category, summary, sources)`。

工具执行由应用侧 `ToolRegistry` 控制；模型只能提供请求，不能执行任意代码。工具结果以 assistant 请求和 user 工具结果消息附加到下一次模型请求。最终响应通过既有 parser 后展示，不写入任何会话或记忆存储。ModelClient 仍接收 role/content 并返回 str，不绑定具体厂商。

## 协议边界与局限

本课最多执行一次工具；多步工具选择和循环上限留给 Lesson 04。工具使用静态 fixture，无网络副作用。工具请求协议是课程内部示例，不等同于任何模型厂商原生 function-calling API；最终 JSON 内容仍可能不符合事实，schema 校验只保证结构。