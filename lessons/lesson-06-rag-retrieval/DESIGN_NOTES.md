# Lesson 06 模块增量与接口说明

## 相较 Lesson 05 新增的需求

客服需要根据共享产品资料回答问题。产品文档不属于用户事实，也不应完整放入每一次模型请求。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| `app/memory/`、`app/session/` | 从 Lesson 05 复制 | 保持近期对话与跨 Session 用户事实的原有生命周期 |
| `app/retrieval/search.py` | 新增 `KeywordRetriever` | 对本地小型语料检索有限的相关资料 |
| `app/retrieval/knowledge_base.json` | 新增共享示例文档 | 提供有稳定来源 ID 的客服知识 |
| `main.py` | 在上下文组装前检索并显示来源 | 让检索证据进入真实模型请求并对用户可见 |

## 数据契约

文档为 `{"source": str, "text": str}`；`KeywordRetriever.search(query)` 返回 `RetrievedDocument(source, text, score)` 列表，最多 top_k 条。结果按 score 降序、source 升序，零命中返回空列表。主流程将片段格式化为 `[source] text` 放进 system 背景，并在回答后显示来源 ID。

长期事实仍按 user_id 读取，短期历史仍按 session_id 读取；检索器不修改或持久化这两种状态。模型供应商协议仍是 role/content 消息与文本响应。

## 协议边界与局限

检索仅使用标准库和本地 JSON，无向量服务或供应商依赖。当前分词器仅识别 ASCII 字母和数字，词面匹配无法覆盖同义表达；top-k 是固定数量而非 token 预算。实际项目需要按语料与语言选择分词、召回和评估方案。