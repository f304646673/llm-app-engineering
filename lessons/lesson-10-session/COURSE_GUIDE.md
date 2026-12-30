# Lesson 10：让 Session 管理身份与生命周期

Lesson 01 已能用固定角色、业务背景和用户输入完成一次模型对话，但应用无法区分同一用户的多段对话。本课从 Lesson 01 选择性延续 ContextBuilder 和 ModelClient，新增 SessionStore 管理用户归属、会话选择与关闭。Session ID 只用于应用侧路由，不进入模型请求。

## 本课流程

```mermaid
flowchart TD
    user_id["用户输入 user_id"] --> create["SessionStore 创建 Session"]
    create --> select["选择当前活动 Session"]
    select --> input["输入本轮问题"]
    input --> context["ContextBuilder 组装规则、背景和问题"]
    context --> model["ModelClient 请求模型"]
    model --> answer["显示回答并返回会话提示符"]
    answer --> select
    select --> command{"会话命令？"}
    command -->|/new| create
    command -->|/use id| select
    command -->|/close| close["关闭当前 Session"]
    close --> select
    command -->|/quit| exit["退出并清理活动 Session"]
```

SessionStore 记录 Session ID、user_id、创建时间和结束时间。它不保存对话消息；切换会话只改变应用路由，不会恢复旧的 user/assistant 历史。

## 核心数据结构

启动后先输入用户标识，再选择或创建 Session，并在当前会话提示符输入任务：

```text
User ID: customer-001
[<session-a>] > When are your support hours?
```

普通请求仍由 Lesson 01 的 ContextBuilder 生成消息。system 内容来自程序预设的客服指令和业务背景；user 内容来自本轮用户输入。Session ID 只用于选择会话，不放入消息列表：

```python
[
    # 程序预设：客服规则和支持时间背景
    {"role": "system", "content": "...instructions... Background: Support hours are Monday to Friday, 9 AM to 5 PM."},
    # 用户自定义输入：当前 Session 中本轮提交的问题
    {"role": "user", "content": "When are your support hours?"},
]
```

ModelClient 从 Chat Completions 响应的 `choices[0].message.content` 取出文本。外层响应示例：

```jsonc
{
    "id": "chatcmpl-example",
    "object": "chat.completion",
    "model": "配置的模型名称",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "我们的客服支持时间为周一至周五上午 9 点至下午 5 点。"
            },
            "finish_reason": "stop"
        }
    ]
}
```

示例缩短了 `content` 正文以突出响应结构；实际客服指令要求使用中文并超过 100 个汉字。

请求里的 `system` 表示程序预设指令，`user` 表示当前用户输入；返回里的 `assistant` 表示模型生成的回答。示例 `finish_reason=stop` 表示本次生成正常结束，不表示 Session 已关闭或对话历史已保存。常见值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)；不同兼容服务可能有差异。

## 运行时场景

运行 `./run.sh` 后输入 User ID。先创建两个 Session，再切换并关闭其中一个：

```text
User ID: customer-001
[<session-a>] > /new
Created Session: <session-b>
[<session-b>] > /list
Active Sessions:
    <session-a>
    <session-b> (current)
[<session-b>] > /use <session-a>
Using Session: <session-a>
[<session-a>] > When are your support hours?
Assistant: ...
[<session-a>] > /close
Closed Session: <session-a>
[no session] > /use <session-b>
Using Session: <session-b>
[<session-b>] > /quit
```

预期 `/list` 只显示当前用户的活动 Session；关闭 A 后，B 仍可选择。模型回答由服务生成，文字可能不同。这个流程观察的是会话身份和生命周期，不是历史恢复。

## 关键代码

### Session 数据与生命周期

`Session` 是不可变的数据对象；`SessionStore` 以 Session ID 为键保存对象。关闭时不删除记录，而是用新的 `ended_at` 替换它，因此仍可判断该 ID 已经结束：

```python
@dataclass(frozen=True)
class Session:
    """保存单段会话的身份与生命周期时间。"""

    session_id: str
    user_id: str
    created_at: datetime
    ended_at: Optional[datetime] = None

    @property
    def is_active(self) -> bool:
        """判断会话是否仍处于活动状态。"""
        return self.ended_at is None


class SessionStore:
    """在内存中管理 Session 的创建、查询和关闭。"""

    def __init__(self, clock: Optional[Callable[[], datetime]] = None):
        """初始化存储器，可注入时钟以便测试。"""
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._sessions: Dict[str, Session] = {}

    def create(self, user_id: str) -> Session:
        """为指定用户创建活动会话，空标识会触发 ValueError。"""
        user_id = user_id.strip()
        if not user_id:
            raise ValueError("user_id must not be empty")
        session = Session(uuid4().hex, user_id, self._clock())
        self._sessions[session.session_id] = session
        return session

    def close(self, session_id: str) -> bool:
        """关闭活动会话；不存在或已关闭时返回 False。"""
        session = self._sessions.get(session_id)
        if session is None or not session.is_active:
            return False
        self._sessions[session_id] = replace(
            session, ended_at=self._clock()
        )
        return True

    def active_for_user(self, user_id: str) -> list[Session]:
        """返回指定用户仍活动的 Session 列表。"""
        return [
            session
            for session in self._sessions.values()
            if session.user_id == user_id and session.is_active
        ]
```

实际实现还允许注入时钟，便于测试固定时间；`get(session_id)` 用于按 ID 查询。创建时验证 user_id 非空，列出活动会话时同时匹配所属用户和活动状态。

### CLI 路由与模型调用

`/use` 不只按 ID 查找，还检查 Session 属于当前 user 且仍活动；`/close` 仅关闭当前选择，并清空选择状态：

```python
selected_session = store.get(session_id)
if (
    selected_session is None
    or selected_session.user_id != user_id
    or not selected_session.is_active
):
    print(f"No active Session found: {session_id}", file=sys.stderr)
    continue
active_session = selected_session

closed_session_id = active_session.session_id
store.close(closed_session_id)
active_session = None
```

普通文本由活动 Session 所在的控制流处理，但只把当前输入交给 ContextBuilder：

```python
if active_session is None:
    print("No Session selected. Use /new or /use <session_id>.")
    continue

messages = context_builder.build_messages(command)
logger.info(
    "Session 发起 LLM 请求 session_id=%s",
    active_session.session_id,
)
answer = ModelClient(settings).complete(messages)
print(f"Assistant: {answer}")
```

这里是 Session 与 Context 的关键边界：活动 Session 决定这条输入能否继续处理，并为日志/路由提供会话标识；`ContextBuilder` 则只接收当前输入，生成预设 system 指令、业务背景和本轮 user 消息。Session ID 不传入 ContextBuilder，也不出现在 `messages` 中。本课还没有 Memory，因此切换 Session 不会改变消息内容，也不会恢复历史；后续课程才会用 Session ID 查出对应历史并放入上下文。程序退出时再遍历当前用户剩余的活动 Session 并逐一关闭。

## 课程递进与边界

本课唯一代码起点是 Lesson 01，保留其 ContextBuilder、ModelClient 和单次对话流程，新增多会话身份、路由与独立生命周期。Session 元数据仅在进程内保存，也不包含消息历史；Lesson 11 将在此基础上加入按 Session 隔离的短期对话历史。

## 总结

Session 回答“当前操作属于哪段会话、会话是否仍活动”。它让应用能够区分并独立关闭并行会话，同时保持模型请求接口不变。
