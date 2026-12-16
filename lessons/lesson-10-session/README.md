# Lesson 10: Session 隔离与生命周期

## 需求引子

Lesson 01 已能用固定角色、业务背景和用户输入完成一次客服对话，但还没有给这次调用分配会话身份。现在需要把对话归属到 user，并能在一次 LLM 调用前创建 Session、调用后结束它。

## 核心原理

```mermaid
flowchart TD
    user["用户输入 user_id"] --> create["SessionStore 为用户创建会话 A、B"]
    create --> select["用户选择会话 A 发起请求"]
    select --> context["ContextBuilder 组装系统背景和本轮问题"]
    context --> request["ModelClient 将消息发送给大模型"]
    request --> answer["大模型返回回答，主程序显示结果"]
    answer --> close["用户关闭会话 A"]
    close --> other["SessionStore 只结束 A，B 仍可选择"]
    other --> note["会话 ID 只用于应用路由，不发送给模型"]
```

入口沿用 Lesson 01 的中文客服指令、背景构造和模型调用。本课新增 SessionStore 管理多个会话的归属和生命周期；你可以切换 Session 发起请求，单独关闭一个后继续使用另一个。这是相较无 Session 流程的可观察差异。

Session ID 用于应用侧选择会话和关联日志，不发送给模型。当前每次请求仍只包含固定 system 指令、业务背景和本轮 user 输入；Session 不保存对话消息，所以切回 Session 不会恢复此前聊天上下文。Lesson 11 才会加入短期 Memory。

本课相较前课新增的模块、Session 与 Memory 的职责边界，以及继承的模型数据契约见[设计说明](DESIGN_NOTES.md)。

## 目录

- `app/model/`、`app/context/`、`app/config.py`：从 Lesson 01 复制并保持不变。
- `app/session/`：本课新增的内存 Session store。
- `main.py`：交互式管理多个 Session，并在当前选中的 Session 中复用前课 ContextBuilder 与 ModelClient 对话。
- `tests/`：保留前课测试，并增加 Session 生命周期及 mock LLM 集成测试。

## 使用步骤与预期结果

```bash
cd lessons/lesson-10-session
python -m venv .venv
./run.sh
```

`run.sh` 在当前终端前台运行程序，继承终端输入输出；程序退出时启动脚本也结束。运行对话需要在共享 `.local/.env` 配置模型参数；将示例占位符替换为自己的值，每项单独一行。单元测试 mock 模型客户端，不需要真实 API Key。程序会提示输入 User ID，然后在当前 Session 提示符输入消息或命令：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

```text
User ID: customer-001
Created Session: <session-a>
[<session-a>] > /new
Created Session: <session-b>
[<session-b>] > /list
Active Sessions:
    <session-a>
    <session-b> (current)
[<session-b>] > /use <session-a>
Using Session: <session-a>
[<session-a>] > When are you open?
Assistant: ...
[<session-a>] > /close
Closed Session: <session-a>
[no session] > /use <session-b>
Using Session: <session-b>
[<session-b>] > What are your support hours?
Assistant: ...
[<session-b>] > /quit
```

按示例先创建两个 Session，再切换、关闭其中一个并继续使用另一个。预期 `/list` 只列出当前用户的活动 Session，`/close` 后提示符变成 `[no session]`，另一个 Session 仍可选；模型回答由实际服务生成。这里的可观察结果是身份和生命周期，而不是历史恢复。

与 Lesson 01 相比，本课给交互增加 user_id 和 Session ID，并允许在多个会话之间路由请求；每次请求内容仍只有固定 Context 和当前问题。这样先把“会话是谁、何时有效”与“保存对话历史”分开，短期历史留到 Lesson 11。

命令：`/new` 新建并切换 Session；`/list` 列出当前用户的活动 Session；`/use <session_id>` 切换会话；`/close` 只关闭当前会话；`/quit` 退出并关闭剩余活动会话。

```bash
python -m unittest discover -s tests -v
```

## 流程日志

每次请求前按顺序逐条以青色 `[LLM上下文]` 显示当前 Session 实际发送的 `role/content`，模型返回后立即以绿色 `[LLM响应]` 显示抽取出的文本，不输出供应商传输 envelope。其他执行事件使用洋红色 `[流程]`。TTY 下逐条刷新；重定向时保留标签但无 ANSI。API Key 会遮盖，用户上下文可能含有其他敏感信息。

## 本课边界

程序启动时为当前用户创建一个 Session；运行期间可继续创建、切换和单独关闭多个 Session。模型调用成功或失败都不会自动关闭当前 Session；它会保持活动状态，直到用户执行 `/close`，或通过 `/quit`、终端中断退出。Session 元数据只保存在进程内，程序退出后消失；Session 本身不保存对话消息，也不决定历史窗口。Lesson 11 在此基础上新增按 Session 隔离的短期 Memory。