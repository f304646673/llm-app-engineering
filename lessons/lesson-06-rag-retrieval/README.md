# Lesson 06: RAG 与外部知识检索

## 需求引子

用户问如何追踪订单时，答案应依据共享产品资料，而不是把整本手册塞进 Prompt，也不能把产品资料混入某位用户的 Memory。

## 核心原理

```mermaid
flowchart TD
    question["用户提交问题"] --> search["检索器按关键词计算文档相关度并选 top-k"]
    search --> docs["返回相关文本片段及来源 ID"]
    history["短期 Memory 读取当前 Session 历史"] --> context["ContextBuilder 组装完整请求上下文"]
    facts["长期 Memory 读取当前用户事实"] --> context
    question --> context
    docs --> context
    context --> request["ModelClient 把问题、历史、事实和片段发送给大模型"]
    request --> model["大模型依据上下文生成回答并列出来源"]
    model --> answer["主程序显示回答和引用来源"]
```

检索针对本地 JSON 文档计算查询词与正文的重叠数，按分数降序、来源标识升序排列。无匹配时不产生引用。当前示例产品语料使用英文词面匹配。

## 模块与目录

- `app/retrieval/search.py`：新增校验过的文档加载和确定性关键词检索。
- `app/retrieval/knowledge_base.json`：共享示例产品资料和来源标识。
- `app/memory/`：继承短期 Session 历史和长期用户事实。
- `main.py`：每次普通问题执行检索，将来源和片段注入 context，并显示命中来源。

## 运行和测试

```bash
cd lessons/lesson-06-rag-retrieval
python -m venv .venv
./run.sh
```

运行对话需配置仓库根目录 `.local/.env` 中的模型参数；将示例占位符替换为自己的值，每项单独一行。可试问 `How do I track my order?`。离线测试：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 与前后课程

本课从 Lesson 05 复制快照；短期 Memory 属于 Session，长期 Memory 属于用户，检索资料则是所有客服共享的外部知识。Lesson 07 会让模型输出可验证的固定结构。

## 使用步骤与预期结果

1. 在仓库根目录 `.local/.env` 配置 `LLM_API_KEY` 和 `LLM_MODEL`，然后启动：

    ```bash
    cd lessons/lesson-06-rag-retrieval
    python -m venv .venv
    ./run.sh
    ```

2. 输入用户 ID，再试一个能命中示例语料的英文问题：

    ```text
    User ID: customer-001
    [<session-id>] > How do I track my order?
    Assistant: ...
    Sources: shipping-tracking
    [<session-id>] > /quit
    ```

可能的结果是回答旁显示 `shipping-tracking`；如果查询词没有命中文档，模型上下文不包含检索片段，CLI 也不会伪造来源。模型措辞会变化。示例语料使用英文关键词，因此用英文查询更容易命中。

Lesson 05 的长期 Memory 保存某个用户明确提供的事实，不适合存储所有用户共享的产品政策。本课新增共享本地知识库检索，把有限的相关片段和来源标签放入当前请求；这样可观察“相关资料进入上下文并有来源”，同时不污染用户 Memory。

## 流程日志

每次请求前按顺序逐条显示实际检索片段/来源、记忆、历史和当前输入的组合，模型返回后立即显示文本。TTY 使用紫色 `[流程]` 并逐条刷新，重定向时无 ANSI；API Key 会遮盖，检索和用户上下文可能含有敏感信息。

## 本课边界

关键词匹配只适合很小的示例语料，不能理解同义词或语义相似度；英文正则分词也不适合中文检索。本课不包含文档切分、Embedding、向量索引或召回质量评估。