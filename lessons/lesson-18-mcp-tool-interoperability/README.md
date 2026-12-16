# Lesson 18：MCP 工具互操作

## 需求引子

Lesson 17 能根据任务选择本地工具，但工具目录和执行仍由应用内的自定义代码提供。不同服务重复实现会让 Agent 的工具选择与供应商接入混在一起。本课通过 MCP 消息适配统一发现和调用接口。

## 核心原理

```mermaid
flowchart TD
    start["MCPClient initialize"] --> list["Server tools/list"]
    list --> map["MCPToolAdapter 映射 ToolDescriptor"]
    map --> catalog["Lesson 17 ToolCatalog 按任务筛选"]
    catalog --> context["只把候选工具写入模型上下文"]
    context --> choose["模型选择一个候选工具"]
    choose --> call["MCP tools/call"]
    call --> result["结构化工具结果映射回内部接口"]
    result --> final["模型生成结构化 final"]
```

MCP adapter 管协议发现和调用，Lesson 17 目录仍负责候选选择，模型仍负责动作决策。本课在进程内用 mock Server 处理相同 JSON-RPC 字典消息，不依赖网络或外部进程。

## 模块边界

- `app/mcp/client.py`：JSON-RPC 2.0 request ID、initialize、tools/list、tools/call 及响应校验。
- `app/mcp/adapter.py`：MCP tool schema 与 Lesson 17 `ToolDescriptor`、工具执行接口之间的映射。
- `app/mcp/testing.py`：离线模拟 Server 和本地 adapter 工厂。
- `app/tools/catalog.py`：延续 Lesson 17 的任务候选选择。
- `main.py`：组合初始化、发现、上下文、模型选择、MCP 调用和 final。

## 运行和测试

```bash
cd lessons/lesson-18-mcp-tool-interoperability
./run.sh
```

真实 LLM 调用需要仓库根目录 `.local/.env` 中的 `LLM_API_KEY` 和 `LLM_MODEL`。MCP 工具服务在本课由本地模拟 Server 提供。离线测试不需要 Key：

```bash
cd lessons/lesson-18-mcp-tool-interoperability
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互与预期结果

```text
You: Check order shipping status for ORD-1001
[流程] 根据任务发现候选工具：['lookup_order']
[LLM上下文] ... Available tool: lookup_order(order_id: string) ...
[流程] MCP tools/call name=lookup_order ...
Summary: Order ORD-1001 has shipped.
```

离线协议测试稳定检查 Server 收到 `initialize`、`tools/list`、`tools/call` 的顺序，调用参数携带当前订单号，结果以结构化字典返回。真实模型的摘要措辞可能变化；验收点是候选来源、协议调用和结果映射正确。

本课唯一代码起点是 Lesson 17，承接任务工具发现和候选选择，只替换工具目录/执行接入为 MCP adapter。Lesson 17 通过本地静态目录调用注册表；本课将 Server tools/list 映射到同一内部描述契约。当前只覆盖工具能力，不支持 MCP 的其他方法或真实网络 transport；后续专项可根据实际产品需求扩展传输和资源能力。

## 非目标

不实现 MCP 完整规范，不提供 stdio/SSE/HTTP 传输，不接入外部 Server，不绑定特定模型供应商协议。