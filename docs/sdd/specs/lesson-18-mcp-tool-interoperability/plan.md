# 实施计划：lesson-18-mcp-tool-interoperability

## 起点

- 定位：扩展：协议。
- 唯一父课：Lesson 17，因其将任务发现与注册执行边界分开。
- 选择性继承：ToolCatalog、模型客户端、一次工具调用协议、结构化响应、日志和测试。
- 不复制 Lesson 03/16 源码；相应工具协议/任务契约仅作为已承接接口。

## 设计

- 新增 `app/mcp/client.py`：JSON-RPC request ID、initialize、tools/list、tools/call 和错误校验。
- 新增 `app/mcp/adapter.py`：将 MCP tool schema 映射为 `ToolDescriptor` 并暴露执行调用。
- 新增本地 `MockMCPServer`，用于离线集成测试；不需要 socket 或外部进程。
- 保留 ToolCatalog 的任务选择职责，mock CLI 先发现候选，再由 adapter 调用对应工具。

## 增量演进

Lesson 17 是唯一源码起点。adapter 将 Server 工具列表映射到 Lesson 17 描述契约；不复制其他 Lesson 源码。

## 验证计划

- 单测覆盖 JSON-RPC request/response、协议错误和工具结果。
- 集成测试验证 initialize→list→call 顺序及一次候选调用。
- 首次启动时自动创建 `.venv`；本课无第三方依赖，创建不可用时回退系统 Python。
- `bash -n run.sh`、`test -x run.sh`、`git diff --check`。