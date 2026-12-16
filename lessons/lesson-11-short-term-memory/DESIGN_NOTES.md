# Lesson 11 模块增量与接口说明

## 相较 Lesson 10 新增的需求

用户在同一 Session 内追问时，模型需要看到近期 user/assistant 对话；不同 Session 的历史必须互相隔离。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| `app/session/`、`app/context/`、`app/model/` | 从 Lesson 10 复制 | 保留会话身份、基础 Context 和供应商请求边界 |
| `app/memory/short_term.py` | 新增 `ShortTermMemoryStore` | 按 Session 保存完整轮次，并返回有限历史副本 |
| `main.py` | 组合历史和单轮 Context | 让后续请求实际携带同 Session 前文；只在成功回答后保存 |
| `tests/test_memory*.py` | 新增 | 验证窗口、隔离、失败不落库和消息顺序 |

## 数据契约

Memory 接受 `session_id`、user 文本和 assistant 文本，追加时要求两条消息都非空。读取返回标准 `{"role": ..., "content": ...}` 字典列表，按时间升序且最多 5 轮。读取结果为副本；清除指定 Session 不影响其他会话。

主流程构造 `[system, ...recent_history, current_user]` 消息序列。模型调用成功后才将当前输入和回答作为一轮追加。失败请求不会写入历史；关闭和退出会清理会话数据。短期 Memory 不跨进程持久化。

## 协议边界与局限

Memory 与模型供应商协议无关。ContextBuilder 和 ModelClient 继续使用 Lesson 10 的 role/content 列表与文本回答契约。历史窗口按轮而非 token 计算，固定 5 轮只适合教学示例；生产系统还需预算、持久化和隐私策略。