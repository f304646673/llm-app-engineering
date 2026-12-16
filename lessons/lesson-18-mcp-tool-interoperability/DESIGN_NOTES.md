# Lesson 18 设计说明

## 相较代码起点的增量

唯一代码父课是 Lesson 17。本课保留 `ToolCatalog`、工具协议、模型客户端和结构化结果接口，新增 `app/mcp/` 将 MCP JSON-RPC 子集适配成既有工具描述与执行契约。

## 数据契约

客户端发送 JSON-RPC 2.0 请求，使用递增整数 ID。initialize 校验版本和 capabilities；tools/list 必须返回对象数组，adapter 需要单一必需字符串参数；tools/call 映射 `structuredContent`，或解析首个 JSON text 内容。错误字段、ID 不匹配、`isError` 和无效结构均显式失败。

`InMemoryMCPServer` 使用同一消息形状做离线模拟，并把工具调用交给本课的本地只读示例 backend。当前 adapter 暴露给 `complete_with_one_tool` 的 `execute(name, arguments)` 接口，因此 Agent 不依赖具体 MCP transport。

## 模型供应商协议边界

MCP JSON-RPC 与模型请求协议彼此独立。模型只收到内部候选描述并返回本课现有 tool-call JSON；MCPClient 不解析模型响应，ToolCatalog 不解析 MCP 消息。

## 局限与非目标

本课只支持同步字典 transport 和 tools 子集，不处理通知、分页、资源、取消或远程传输。生产使用需要单独选择并验证 transport；本地 mock 验证不等于完整 MCP 合规测试。