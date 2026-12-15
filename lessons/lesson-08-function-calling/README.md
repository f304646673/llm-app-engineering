# Lesson 08: Function calling / Tool use

## 需求引子

Lesson 07 已能解析稳定的客服结果，但模型仍无法查询动态业务数据。订单状态不能靠产品资料或模型猜测，应用需要让模型提出工具请求，再由程序决定是否执行。

## 核心原理

```mermaid
flowchart TD
    context["应用读取对话状态并加入工具说明"] --> request["ModelClient 请求大模型判断：回答还是调用工具"]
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
    valid -- "是" --> save["显示结果并将摘要保存到短期 Memory"]
    valid -- "否" --> reject["拒绝结果，不写入对话历史"]
```

工具请求只能指向已注册的 `lookup_order`，参数必须是合法订单号；应用不执行模型生成的代码。工具结果回传后，最终响应仍必须符合 Lesson 07 的 `category`、`summary`、`sources` 契约。

## 模块与目录

- `app/output/parser.py`：新增标准库 JSON 解析器、响应数据对象和验证异常。
- `app/tools/`：本课新增工具请求协议、白名单注册表、订单查询 fixture 和单次执行器。
- `app/retrieval/`：沿用 Lesson 06 检索器与示例知识库。
- `app/memory/`、`app/session/`：沿用两种 Memory 和会话生命周期。
- `main.py`：组合上下文、工具执行与最终响应解析，展示工具轨迹并把有效摘要存为 assistant 历史。

## 运行和测试

```bash
cd lessons/lesson-07-structured-output
python -m venv .venv
./run.sh
```

运行对话需配置仓库根目录 `.local/.env` 中的模型参数；将示例占位符替换为自己的值，每项单独一行。离线测试：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 课程中的承上启下

本课从 Lesson 07 继承结构化响应、上下文、Session、Memory 和 RAG。Lesson 07 解决“模型如何给程序可读的结果”，本课进一步解决“程序如何把请求交给明确的业务函数”：模型提出 `lookup_order` 请求，应用校验工具名和参数、最多执行一次，再把订单结果交回模型。这样既能从 CLI 看到工具确实被调用，也能测试参数错误不会触发未注册行为。

本课刻意只允许一次调用；当问题需要根据第一项结果继续选择工具时，单次往返就不够了。Lesson 09 将把这段执行扩展为带最大步数的 Loop。示例订单是本地只读数据，不是真实订单服务。

## 使用步骤与预期结果

1. 在仓库根目录 `.local/.env` 配置 `LLM_API_KEY` 和 `LLM_MODEL`，然后启动：

    ```bash
    cd lessons/lesson-07-structured-output
    python -m venv .venv
    ./run.sh
    ```

2. 输入用户 ID，询问示例订单状态：

    ```text
    User ID: customer-001
    [<session-id>] > Where is order ORD-1001?
    [流程] 工具调用开始 name=lookup_order arguments={"order_id": "ORD-1001"}
    [流程] 工具执行完成 name=lookup_order result={"estimated_delivery": "2026-12-18", ...}
    Category: shipping
    Summary: ...
    Sources: None
    [<session-id>] > /quit
    ```

工具结果和模型最终措辞可能变化；稳定的预期是只调用 `lookup_order` 一次、第二次模型请求能看到订单结果、最终响应通过既有 parser，且只有摘要进入后续历史。离线测试不需要 API Key：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 流程日志

模型请求前逐条显示真实上下文，模型返回后立即显示文本；ToolRegistry 在执行边界实时显示工具名、参数、结果或失败，不在入口事后回放。TTY 使用紫色 `[流程]` 并逐条刷新，重定向时无 ANSI；API Key 会遮盖。

## 本课边界

本课不实现多工具循环、自动规划或真实订单系统；模型输出是工具请求，不代表工具已执行。协议使用教学用文本 JSON，不依赖厂商专用 function-calling 格式。