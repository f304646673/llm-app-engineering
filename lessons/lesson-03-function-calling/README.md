# Lesson 03：Tool Use 与应用侧工具调用

## 需求引子

Lesson 02 已能解析稳定的客服结果，但模型仍无法查询动态业务数据。订单状态不能靠模型猜测；应用需要接收一个明确的工具请求，由本地程序校验、执行并回传结果。

## 核心原理

```mermaid
flowchart TD
    context["Lesson 02 ContextBuilder 加入工具说明"] --> request["ModelClient 请求模型判断：回答还是调用工具"]
    request --> choice{"模型返回哪种动作？"}
    choice -- "工具请求" --> parse["解析工具名和 JSON 参数"]
    parse --> validate_tool["应用校验工具已注册且参数格式正确"]
    validate_tool --> execute["白名单函数查询订单一次"]
    execute --> append["应用把工具请求和结果追加到消息上下文"]
    append --> followup["再次请求大模型根据工具结果生成回答"]
    choice -- "直接回答" --> final["读取大模型的结构化最终答复"]
    followup --> final
    final --> validate["解析并校验分类、摘要和来源"]
    validate --> valid{"结构有效？"}
    valid -- "是" --> display["显示校验后的字段"]
    valid -- "否" --> reject["报告错误并停止当前请求"]
```

工具请求只能指向已注册的 `lookup_order`，参数必须是合法订单号；应用不执行模型生成的代码。工具结果回传后，最终响应仍必须符合 Lesson 02 的 `category`、`summary`、`sources` 契约。

## 代码起点与增量

唯一代码父课是 Lesson 02。保留配置、ContextBuilder、ModelClient、实时流程日志和 SupportResponse parser；新增 `app/tools/` 的文本 JSON 动作协议、白名单注册表和单次执行器。入口接受一条用户请求，不创建 Session、不保存 Memory，也不检索 RAG。

- `app/output/parser.py`：从 Lesson 02 继承最终响应验证。
- `app/tools/protocol.py`：解析工具请求或最终响应。
- `app/tools/registry.py`：校验工具名和参数，并执行本地订单查询。
- `app/tools/runner.py`：允许零次或一次工具调用，回传结果后校验 final。
- `main.py`：组合父课请求流程与单次工具往返。

## 运行和测试

运行对话需在仓库根目录 `.local/.env` 配置模型参数；示例占位符需替换为自己的值：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

从仓库根目录运行：

```bash
cd lessons/lesson-03-function-calling
python -m venv .venv
./run.sh
```

## 使用步骤与预期结果

输入需要查询的订单问题：

```text
You: Where is order ORD-1001?
[流程] 工具调用开始 name=lookup_order arguments={"order_id": "ORD-1001"}
[流程] 工具执行完成 name=lookup_order result={"estimated_delivery": "2026-12-18", ...}
Category: shipping
Summary: The order has shipped. Tracking number TRK-1001 is available.
Sources: None
```

模型可能直接回答无需订单数据的问题。对订单查询，稳定预期是 `lookup_order` 最多执行一次、第二次模型请求包含工具结果、最终响应通过父课 parser。工具只读取本地 fixture。离线测试不需要 API Key：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 课程递进

Lesson 02 的相同请求只能得到结构化文本，不能查询实时业务事实；Lesson 03 保留原响应契约，只增加“请求工具—应用执行—结果回传”这一轮。若用户需要根据第一项结果继续选择工具，单次工具往返就不够，Lesson 04 将增加有界循环。

## 协议边界与日志

工具请求使用本课程的文本 JSON 协议；它是应用侧教学契约，不是供应商原生 Function Calling API，也不是 MCP。工具请求不代表工具已执行，只有注册表执行后才产生结果。ModelClient 请求前以青色 `[LLM上下文]` 显示真实消息，响应后以绿色 `[LLM响应]` 显示归一文本；ToolRegistry 在执行边界以洋红色 `[流程]` 显示参数、结果或错误。所有事件逐条刷新，重定向时保留标签但无 ANSI，凭据会遮盖。