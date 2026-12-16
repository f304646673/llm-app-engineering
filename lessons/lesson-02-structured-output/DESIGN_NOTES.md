# Lesson 02 模块增量与接口说明
# Lesson 02 设计说明

## 唯一代码起点

本课从 Lesson 01 延续配置、`ContextBuilder`、`ModelClient` 和 `app/console.py`。不从 RAG、Session 或 Memory 快照复制代码；这些能力不参与本课的结构化响应流程。

## 相较父课的最小增量

| 路径 | 演进 | 职责 |
| --- | --- | --- |
| `app/context/`、`app/model/`、`app/console.py` | 保留 Lesson 01 接口 | 构造并实时展示请求，返回模型文本 |
| `app/output/parser.py` | 新增 | 将文本解析为 `SupportResponse` 并验证严格字段契约 |
| `main.py` | 必要修改 | 在 Context 指令中声明 JSON 格式，解析并展示结果 |
| `tests/test_output*.py` | 新增 | 覆盖 schema 边界和单次入口成功/失败行为 |

## 数据契约

输入是模型返回的字符串。成功结果为不可变 `SupportResponse(category: str, summary: str, sources: List[str])`；对象必须恰有三个指定字段，前两项非空，sources 每项为非空字符串。解析失败统一抛出 `OutputValidationError`。

ModelClient 的供应商边界仍是 `role/content` 消息到文本字符串；Output parser 位于 ModelClient 之后，不绑定具体厂商。有效结构只用于本次 CLI 展示，不写入 Session 或 Memory。

## 局限

普通文本提示不能保证模型总是遵守 JSON 契约，因此程序必须验证。解析器不接受 Markdown fence 或额外字段，不做自动修复；`sources` 只检查结构，不验证来源真实性。本课没有检索能力，来源列表可为空。