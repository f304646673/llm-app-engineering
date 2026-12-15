# Lesson 07 模块增量与接口说明

## 相较 Lesson 06 新增的需求

检索已经提供依据，但任意自然语言输出不便由程序稳定展示或继续处理。本课规定一个小型响应结构并在应用边界验证。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| `app/session/`、`app/memory/`、`app/retrieval/` | 从 Lesson 06 复制 | 保留会话、两类记忆和有来源的产品资料 |
| `app/output/parser.py` | 新增 `SupportResponse` 和 `parse_response()` | 将模型文本解析为严格校验的数据对象 |
| `main.py` | 增加 JSON 输出约束与字段展示 | 将有效摘要作为 assistant 消息写回短期 Memory |
| `tests/test_output*.py` | 新增 | 覆盖有效 JSON、schema 错误、无效输出不落历史和后续摘要复用 |

## 数据契约

输入是模型返回的字符串。成功结果为不可变 `SupportResponse(category: str, summary: str, sources: List[str])`；对象必须恰有三个指定字段，前两项非空，sources 每项为非空字符串。解析失败统一抛出 `OutputValidationError`。

主流程只在解析成功后输出字段并保存 `summary`；原始 JSON 不作为 assistant 历史。模型调用协议仍返回 str，解析器隔离在 ModelClient 之后，不绑定具体厂商。

## 协议边界与局限

输出约束由普通文本指令表达，不能保证模型永远合规，因此仍必须验证。解析器不接受 Markdown fence 或额外字段，不做自动修复；sources 的语义真实性仍需由应用或更强的 schema/引用检查进一步保障。