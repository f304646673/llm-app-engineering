# Lesson 13：RAG 与外部知识检索

## 需求引子

Lesson 01 的客服 Context 只能携带固定背景。产品资料逐渐增多后，不适合把整份手册放入每次请求；回答还需要展示实际命中的资料来源。

## 核心原理

```mermaid
flowchart TD
    query["输入一条客服问题"] --> retrieve["关键词检索本地共享知识库"]
    retrieve --> ranked["返回有限片段及来源 ID"]
    ranked --> background["Lesson 01 ContextBuilder 组装背景"]
    query --> background
    background --> model["Lesson 01 ModelClient 请求模型"]
    model --> answer["显示回答和命中来源"]
```

检索针对本地 JSON 文档计算查询词与正文的重叠数，按分数降序、来源标识升序排列。无匹配时不产生引用。当前示例产品语料使用英文词面匹配。

## 模块边界

- `app/retrieval/search.py`：校验文档并提供确定性 top-k 关键词检索。
- `app/retrieval/knowledge_base.json`：共享示例产品资料和稳定来源标识。
- `app/context/`、`app/model/`、`app/console.py`：延续 Lesson 01 的上下文、模型文本响应和实时请求日志契约。
- `main.py`：只处理一条问题，将检索片段注入当前 Context 并显示命中来源；不维护跨请求状态。

## 配置与运行

真实模型对话需要在仓库根目录 `.local/.env` 配置以下变量，每项单独一行：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

启动程序：

```bash
cd lessons/lesson-13-rag-retrieval
./run.sh
```

输入英文示例问题：

```text
Question: How do I track my order?
```

离线测试不需要 API Key：

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互

模型回答属于非确定输出，下面仅展示可能结果。稳定的验收点是：实际待发 system 消息包含命中的片段和 `[shipping-tracking]` 来源，user 消息是本次问题，回答后显示同一来源；未命中时不显示伪造来源。

```text
Question: How do I track my order?
[LLM上下文] 第 1 次 LLM 上下文消息[1/2] role=system content="... [shipping-tracking] ..."
[LLM上下文] 第 1 次 LLM 上下文消息[2/2] role=user content="How do I track my order?"
[流程] 第 1 次 LLM 请求开始，当前上下文消息数=2
[LLM响应] 第 1 次 LLM 响应 content="..."
Assistant: ...
Sources: shipping-tracking
```

流程日志在请求前以青色 `[LLM上下文]` 逐条显示实际待发消息，模型返回后以绿色 `[LLM响应]` 同步显示归一文本；检索与其他执行事件使用洋红色 `[流程]`。TTY 下逐条刷新，重定向时保留标签但不含 ANSI 控制码。上下文日志可能包含用户输入和产品资料，仅用于当前终端观察，不写入新的日志文件。

## 课程演进

Lesson 13 是扩展分支，唯一代码起点为 Lesson 01 `lessons/lesson-01-context-engineering`。本课选择性延续其 ContextBuilder、ModelClient、配置和 console；Lesson 01 会把固定客服背景直接放入 Context，本课新增本地检索器，只把与当前问题相关的有限片段及来源放入同一背景。Session、Memory 或 Lesson 12 的代码都不是本课代码来源。

这使共享资料与用户事实保持分离，并能从请求日志观察“查询命中什么、哪些证据发送给模型”。当前词面检索不理解同义表达，也不适合大语料；进一步扩展应替换检索策略并评估召回质量，而不是扩大本课的状态管理范围。

## 本课边界

不引入向量数据库、Embedding、外部检索服务、文档摄取管线或复杂召回评估。英文正则分词不适合中文检索；当前 JSON 语料仅用于离线、确定性教学示例。