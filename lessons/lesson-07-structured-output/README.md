# Lesson 07: 结构化输出与验证

## 需求引子

Lesson 06 能把相关产品资料交给模型，但模型答案仍是任意文本。程序需要稳定展示客服分类、摘要和引用来源，也要拒绝不符合约定的响应。

## 核心原理

```mermaid
flowchart TD
    state["应用读取 Session、Memory 和 RAG 结果"] --> context["ContextBuilder 加入背景与 JSON 字段要求"]
    context --> request["ModelClient 请求大模型按约定返回 JSON"]
    request --> raw["大模型返回文本响应"]
    raw --> validator["解析 JSON 并校验字段、类型和非空值"]
    validator --> valid{"响应是否符合结构契约？"}
    valid -- "是" --> result["提取分类、摘要和来源"]
    result --> display["主程序显示校验后的字段"]
    display --> save["短期 Memory 只保存摘要"]
    valid -- "否" --> reject["报告校验错误，不显示为成功答案，也不写历史"]
```

响应必须是恰含 `category`、`summary`、`sources` 的 JSON 对象；前两者是非空字符串，sources 是字符串数组。无效响应被拒绝，不会成为后续对话历史。

## 模块与目录

- `app/output/parser.py`：新增标准库 JSON 解析器、响应数据对象和验证异常。
- `app/retrieval/`：沿用 Lesson 06 检索器与示例知识库。
- `app/memory/`、`app/session/`：沿用两种 Memory 和会话生命周期。
- `main.py`：要求 JSON 响应，展示校验字段，并把有效摘要存为 assistant 历史。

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

## 与前后课程

本课复制 Lesson 06；Session、短期/长期 Memory、检索和模型文本接口保持原样，只新增输出解析边界。Lesson 08 将在结构化结果基础上引入一次工具调用。

## 使用步骤与预期结果

1. 在仓库根目录 `.local/.env` 配置 `LLM_API_KEY` 和 `LLM_MODEL`，然后启动：

    ```bash
    cd lessons/lesson-07-structured-output
    python -m venv .venv
    ./run.sh
    ```

2. 输入用户 ID，再提问一个能命中产品资料的问题：

    ```text
    User ID: customer-001
    [<session-id>] > How do I track my order?
    Category: shipping
    Summary: ...
    Sources: shipping-tracking
    [<session-id>] > /quit
    ```

字段值由模型生成，可能变化；程序稳定要求返回恰含 `category`、`summary`、`sources` 的有效 JSON。若格式或字段不符合约定，会显示 `Invalid structured response: ...`，并继续等待输入；该次无效响应不会写入短期历史。成功后可继续追问，后续请求会把有效 `summary` 作为 assistant 历史。

Lesson 06 把检索资料交给模型，但模型只返回任意文本；本课在既有 Session、两类 Memory 和 RAG 流程上增加严格解析边界，让下游能分别读取分类、摘要和来源。步骤先用相关问题触发检索，再验证结构字段与摘要复用，体现“结构化输出是流程中的可校验数据契约”，而不是更换模型客户端。

## 流程日志

每次请求前按顺序逐条显示包含结构化输出约束的实际 `role/content`，模型返回的原始文本在 parser 执行前立即显示。TTY 使用紫色 `[流程]` 并逐条刷新，重定向时无 ANSI；API Key 会遮盖，其他上下文可能含有敏感信息。

## 本课边界

解析器不修复 Markdown fence、截断 JSON 或错误字段，也不依赖供应商专有 JSON 模式。当前使用手写的少量标准库校验，不是通用 schema 框架。