# Lesson 13 模块增量与接口说明

## 唯一代码起点

Lesson 13 的唯一直接父课为 Lesson 01：`lessons/lesson-01-context-engineering`。本课选择性保留其配置、ContextBuilder、ModelClient、console 和必要测试；不从 Lesson 12 或其他 Lesson 复制源码，也不在运行时导入其他课程。

Lesson 02 的来源/结构化输出契约不是本课的第二代码起点；本课只将检索来源作为普通文本上下文及 CLI 来源标签展示。

## 模块演进

| 模块 | 演进 | 职责与解决的问题 |
| --- | --- | --- |
| `app/config.py`、`app/context/`、`app/model/`、`app/console.py` | 选择性延续 Lesson 01 | 保持配置、客服上下文、模型文本响应和实际请求日志契约。 |
| `app/retrieval/search.py` | 新增 `KeywordRetriever` | 对本地小型语料检索有限的相关资料，并在实际打分/排序处输出查询、命中词、候选分数、rank、top-k 取舍和被选正文。 |
| `app/retrieval/knowledge_base.json` | 新增共享示例文档 | 提供有稳定来源 ID 的客服知识。 |
| `main.py` | 扩展单次请求 | 把当前查询的命中文档作为有来源标签的背景，返回后展示来源。 |
| `tests/test_retrieval*.py` | 新增 | 覆盖 top-k、稳定排序、无匹配、格式错误和真实请求上下文注入。 |

## 数据契约

文档为 `{"source": str, "text": str}`；`KeywordRetriever.search(query, secret="")` 返回 `RetrievedDocument(source, text, score)` 列表，最多 top_k 条。结果按 score 降序、source 升序，零命中返回空列表。检索日志报告查询词、知识库文档数、每个命中候选的匹配词/分数/rank/选择状态和入选正文；无候选时记录未命中。日志通过 `print_process` 输出并传入 key 供遮盖，且发生在 ContextBuilder 与 ModelClient 调用前。入口将片段格式化为 `[source] text` 放进 ContextBuilder 的背景消息，并在回答后显示同一组来源 ID。

每次进程只接收一条问题；检索内容只构成该次 ModelClient 请求，不写入 Session 或 Memory，也不进入后续任务。模型接口仍接收 role/content 消息并返回文本。

## 模型供应商协议边界

检索只使用标准库和本地 JSON；它不依赖模型供应商协议。ContextBuilder 负责内部消息结构，ModelClient 负责将其发送至模型并返回文本。本课不要求模型按结构化 JSON 输出，也不把模型生成的来源声明当作权威依据；CLI 展示的来源来自本地检索结果。

## 局限与非目标

当前分词器仅识别 ASCII 字母和数字，词面匹配无法覆盖同义表达；top-k 是固定数量而非 token 预算。日志只反映当前词面算法实际看到的候选，不代表语义相关性；遇到包含配置凭据的查询时，日志中的原查询和派生词均避免输出凭据。课程不包含用户事实、会话历史、向量服务、Embedding、文档切分或召回评估。实际项目应按语言和语料选择检索策略并独立评估。