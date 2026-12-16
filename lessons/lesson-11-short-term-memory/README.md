# Lesson 11: 短期 Memory：对话历史

## 需求引子

用户追问“那它什么时候送到？”时，Lesson 10 的模型请求只包含当前输入，无法知道“它”指什么。本课把已完成的对话轮次保存在当前 Session，并把有限的近期历史放回下一次请求。

## 核心原理

```mermaid
flowchart TD
    input["用户选择 Session 并输入追问"] --> load["Memory 按 Session ID 读取最近 5 轮"]
    load --> context["ContextBuilder 组合 system、历史和本轮问题"]
    context --> request["ModelClient 请求大模型生成回答"]
    request --> success{"模型是否成功返回回答？"}
    success -- "是" --> display["主程序显示回答"]
    display --> append["Memory 将用户问题和回答作为完整一轮追加"]
    append --> next["下次同一 Session 请求时重新读取历史"]
    success -- "否" --> discard["报告请求失败，不写入不完整轮次"]
```

历史只在模型回答成功后写入，避免请求失败留下悬空用户消息。历史按 Session 隔离，关闭 Session 或退出时清除；新 Session 不会继承旧对话。

## 模块与目录

- `app/session/`：继承 Lesson 10，管理会话身份和生命周期。
- `app/memory/short_term.py`：新增按 Session 保存有限消息历史的内存存储器。
- `app/context/`、`app/model/`：沿用角色/背景构造和文本模型调用接口。
- `main.py`：把近期历史组合进模型请求，成功后保存本轮。
- `tests/`：验证轮次窗口、隔离、错误回退与端到端请求消息。

## 运行和测试

```bash
cd lessons/lesson-11-short-term-memory
python -m venv .venv
./run.sh
```

运行对话需配置仓库根目录 `.local/.env` 中的模型参数；将示例占位符替换为自己的值，每项单独一行。不需要 API Key 的离线测试：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 与前后课程

本课复制 Lesson 10 的独立快照并新增当前 Session 的对话历史。Session 仍只负责身份，Memory 负责保存消息，ContextBuilder 负责选择请求内容，ModelClient 不变。Lesson 12 将进一步解决 Session 之间的明确用户事实如何保留。

## 使用步骤与预期结果

1. 在仓库根目录 `.local/.env` 配置 `LLM_API_KEY` 和 `LLM_MODEL`，然后启动：

    ```bash
    cd lessons/lesson-11-short-term-memory
    python -m venv .venv
    ./run.sh
    ```

2. 输入用户 ID 后，在同一 Session 里先提供一条信息，再追问：

    ```text
    User ID: customer-001
    [<session-a>] > My order number is 12345.
    Assistant: ...
    [<session-a>] > What was my order number?
    Assistant: ...
    [<session-a>] > /new
    [<session-b>] > What was my order number?
    Assistant: ...
    [<session-b>] > /quit
    ```

同一 Session 的第二个模型请求会带上第一轮 user/assistant 消息；`/new` 后的新 Session 不带旧历史，模型可能表示缺少信息。回答文本不固定，稳定的预期是请求上下文按 Session 隔离。这样设计是为了让“近期对话帮助追问”以及“新会话不继承旧对话”都可观察。

Lesson 10 只区分会话身份，切回 Session 也没有历史；本课新增按 Session 保存最近完整轮次的短期 Memory。它仍只在当前进程有效，跨 Session 保留的明确事实属于下一课 Lesson 12。

## 流程日志

每次请求前按顺序逐条以青色 `[LLM上下文]` 显示当前 Session 的短期历史、system context 与当前输入；模型返回后立即以绿色 `[LLM响应]` 显示抽取出的文本。其他执行事件使用洋红色 `[流程]`。TTY 下逐条刷新，重定向时无 ANSI。API Key 会遮盖，实际会话历史可能包含敏感内容。

## 本课边界

历史仅驻留内存，窗口按完整轮次限制为 5 轮；没有摘要、跨 Session 记忆或持久化。