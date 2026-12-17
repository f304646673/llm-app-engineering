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

模型回答属于非确定输出，下面仅展示可能结果。检索过程本身是本地确定性逻辑：查询会转换为小写词项，按查询词与文档词项交集数量打分，分数相同按来源 ID 字典序排列，再截取 top-k（2）。

```text
Question: How do I track my order?
[流程] RAG 检索开始：query="How do I track my order?"；query_terms=["do", "how", "i", "my", "order", "track"]；knowledge_documents=4；top_k=2；score=unique query/document term overlap
[流程] RAG 候选：rank=1；source=shipping-tracking；score=2；matched_terms=["order", "track"]；selected=yes
[流程] RAG 已选择证据：source=shipping-tracking；text="Orders can be tracked from the shipping confirmation email using the tracking link. Tracking updates may take up to 24 hours to appear."
[流程] RAG 候选：rank=2；source=returns-policy；score=1；matched_terms=["order"]；selected=yes
[流程] RAG 已选择证据：source=returns-policy；text="Unused items can be returned within 30 days of delivery. The original order number is required to start a return."
[流程] RAG 候选：rank=3；source=shipping-cost；score=1；matched_terms=["order"]；selected=no
[流程] RAG 检索完成：matched_candidates=3；selected_documents=2
[LLM上下文] 第 1 次 LLM 上下文消息[1/2] role=system content="... [shipping-tracking] ..."
[LLM上下文] 第 1 次 LLM 上下文消息[2/2] role=user content="How do I track my order?"
[流程] 第 1 次 LLM 请求开始，当前上下文消息数=2
[LLM响应] 第 1 次 LLM 响应 content="..."
Assistant: ...
Sources: shipping-tracking, returns-policy
```

`rank=3` 的 shipping-cost 虽然有一个匹配词，但被 top-k 排除；产品质保没有匹配词，因此不会成为候选。被选中的两段正文会以 `[source] text` 放进 system 背景，最终来源列表使用同一批来源。输入 `zzzzquux no-match-token` 会记录 `RAG 未命中`，上下文不注入检索资料，也不显示来源行。检索事件使用洋红色 `[流程]`，实际待发消息使用青色 `[LLM上下文]`，模型返回文本使用绿色 `[LLM响应]`；TTY 下逐条刷新，重定向时保留标签但不含 ANSI 控制码。日志输出会遮盖配置中的 API key。

## 课程演进

Lesson 13 是扩展分支，唯一代码起点为 Lesson 01 `lessons/lesson-01-context-engineering`。本课选择性延续其 ContextBuilder、ModelClient、配置和 console；Lesson 01 会把固定客服背景直接放入 Context，本课新增本地检索器，只把与当前问题相关的有限片段及来源放入同一背景。Session、Memory 或 Lesson 12 的代码都不是本课代码来源。

这使共享资料与用户事实保持分离，并能从请求日志观察“查询命中什么、哪些证据发送给模型”。当前词面检索不理解同义表达，也不适合大语料；进一步扩展应替换检索策略并评估召回质量，而不是扩大本课的状态管理范围。

## 本课边界

不引入向量数据库、Embedding、外部检索服务、文档摄取管线或复杂召回评估。英文正则分词不适合中文检索；当前 JSON 语料仅用于离线、确定性教学示例。