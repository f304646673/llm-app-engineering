# 功能规格：lesson-11-short-term-memory

状态：已验证

## 问题

Lesson 10 能区分 Session，但每次请求只发送当前输入。用户追问或使用代词时，模型看不到同一 Session 的前文。

## 用户场景

作为客服用户，我需要在同一 Session 中自然追问，以便模型能结合近期对话回答；切换到另一个 Session 时，不应带入前一段对话。

## 目标

- 新增短期 Memory，按 Session 保存成功的 user/assistant 消息对。
- 每次请求把最近有限轮历史和当前输入一起交给 Lesson 01 ContextBuilder 与 ModelClient。
- 在交互入口中展示多轮历史实际影响后续模型请求。

## 非目标

- 不实现跨进程持久化、摘要、自动事实抽取、长期用户画像或向量检索。
- 不改变 Session 身份与生命周期 API，不把 Session ID 发给模型。

## 功能要求

- **FR-1：** MemoryStore 按 Session ID 隔离消息，并只在模型回答成功后追加完整对话轮次。
- **FR-2：** 请求上下文包含配置数量内的最近历史轮次、固定 system context 和本轮 user 输入；不能重复加入本轮输入。
- **FR-3：** 新 Session 的历史为空；关闭 Session 时清理其短期历史。
- **FR-4：** 模型调用失败时不保存不完整轮次，Session 仍可继续交互。

## 验收标准

- **AC-1：** 给定 Session A 已完成一轮对话，下一次 A 的请求包含该轮 user/assistant 消息。
- **AC-2：** 给定 A、B 各自有消息，切换 Session 后请求仅包含当前 Session 的历史。
- **AC-3：** 超出历史轮数上限时只发送最近轮次，且 system 与当前 user 消息仍在。
- **AC-4：** 模型失败后历史长度不变；关闭 Session 后历史被清除。

## 约束

- Python 标准库实现，离线单测 mock ModelClient。
- 必须保持 Lesson 10 的 SessionStore 与 ModelClient 接口。
- 配置仍通过环境变量读取，不新增密钥或网络依赖。

## 失败场景

- 空 Session ID、空消息或非法历史窗口配置应明确报错。
- 模型请求失败不应写入半轮历史。

## 依赖与待确认问题

- 无外部依赖；历史默认保留最近 5 轮。

## 通用实时流程日志

- **FR-LOG：** 沿用前课通用 `app/console.py` 与 ModelClient 边界；每次请求前逐条显示实际短期历史、system context 和当前输入，返回后显示模型文本，不回放历史日志。
- **AC-LOG：** 离线集成测试验证展示的上下文与发送给 mock ModelClient 的消息一致且顺序相同；TTY 颜色/flush、非 TTY 无 ANSI、API Key 不泄漏。

## 验证方式

- 离线测试：`PYTHONPATH=. python -m unittest discover -s tests -v`。
- 手动或运行检查：两个 Session 交替对话，确认上下文隔离；`bash -n run.sh`。