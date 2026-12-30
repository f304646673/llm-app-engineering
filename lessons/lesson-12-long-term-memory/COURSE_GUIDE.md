# Lesson 12：用长期 Memory 保留跨 Session 用户事实

Lesson 11 的短期历史属于单个 Session，关闭会话或程序退出后就会消失。对于用户明确要求记住的稳定偏好，需要在新 Session 继续使用。本课从 Lesson 11 选择性延续 Session、短期 Memory、ContextBuilder 和 ModelClient，新增按 user_id 持久化的长期事实。

## 本课流程

```mermaid
flowchart TD
    remember["用户输入 /remember <fact>"] --> save["LongTermMemoryStore 按 user_id 写入 JSON"]
    query["用户在当前 Session 提问"] --> short["读取当前 Session 最近 5 轮"]
    query --> facts["读取当前 user_id 的长期事实"]
    short --> context["ContextBuilder 组合规则、事实、历史和本轮问题"]
    facts --> context
    context --> model["ModelClient 请求模型"]
    model --> success{"模型回答成功？"}
    success -->|是| answer["显示回答并保存短期对话轮次"]
    answer --> query
    success -->|否| fail["报告失败，不写入未完成对话"]
    memory["/memory 查看，/forget <index> 删除"] --> facts
```

只有 `/remember` 会显式写入长期事实；普通对话不会自动抽取或推断事实。每个用户的事实存入本地 JSON 文件，模型请求只读取当前 user_id 的列表。短期历史仍由 session_id 隔离，并在成功回答后追加。

## 核心数据结构

长期文件以 user_id 为键，保存用户明确提供的事实：

```json
{
    "customer-001": [
        "Please use concise replies."
    ]
}
```

普通请求把几类内容组合起来。system 由程序预设规则、固定业务背景及当前 user_id 的已保存事实构成；后续 user/assistant 消息来自当前 Session 的短期 Memory；末尾 user 是本轮输入：

```python
[
    # 程序预设：客服指令、支持时间；追加当前 user_id 显式保存的事实
    {"role": "system", "content": "...instructions... Background: Support hours are Monday to Friday, 9 AM to 5 PM.\nUser facts:\n- Please use concise replies."},
    # 短期 Memory：当前 Session 之前成功完成的消息
    {"role": "user", "content": "I need help with my order."},
    {"role": "assistant", "content": "我可以协助查询，请提供订单信息。"},
    # 用户自定义输入：本轮问题
    {"role": "user", "content": "What are your support hours?"},
]
```

ModelClient 从 Chat Completions 返回体的 `choices[0].message.content` 提取回答文本。外层响应示例：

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
                "content": "我们的客服时间是周一至周五上午 9 点到下午 5 点，我会按你保存的偏好简洁回答。"
            },
            "finish_reason": "stop"
        }
    ]
}
```

示例缩短了 `content` 正文以突出响应结构；实际客服指令要求使用中文并超过 100 个汉字。

请求中的 `system` 承载程序预设内容及按 user_id 读取的事实，历史 `assistant` 是模型先前的回答，当前 `user` 是用户本轮输入；返回里的 `assistant` 表示模型新生成的回答。`finish_reason=stop` 表示本次生成正常结束，不代表事实已持久化或下一 Session 已创建。常见取值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)；不同兼容服务可能存在差异。

## 运行时场景

启动 `./run.sh`，输入用户 ID，显式保存偏好后新建 Session：

```text
User ID: customer-001
[<session-a>] > /remember Please use concise replies.
Saved fact.
[<session-a>] > /memory
Saved facts:
  1. Please use concise replies.
[<session-a>] > /new
[<session-b>] > /memory
  1. Please use concise replies.
[<session-b>] > Please use my saved preference. What are the support hours?
Assistant: ...
[<session-b>] > /quit
```

新 Session 仍能通过 `/memory` 查看该用户的事实，普通请求也会将其加入 system 内容；Session A 的普通对话历史不会出现在 Session B 的请求中。若换一个 user_id，其 `/memory` 列表为空。回答文本由模型生成，稳定验收点是当前用户事实跨 Session 可读取、不会混入其他用户请求。

## 关键代码

### 长期 Memory 的结构

`LongTermMemoryStore` 接收文件路径，按 user_id 保存字符串列表。`remember` 先读取并校验现有 JSON，再追加事实；`forget` 的界面序号从 1 开始：

```python
class LongTermMemoryStore:
    """使用 JSON 文件保存用户明确要求记住的事实。"""

    def __init__(self, path: Path):
        """设置事实文件路径。"""
        self.path = Path(path)

    def remember(self, user_id: str, fact: str) -> None:
        """为用户追加非空事实并持久化。"""
        user_id = user_id.strip()
        fact = fact.strip()
        if not user_id or not fact:
            raise ValueError("user_id and fact must not be empty")
        data = self._read()
        data.setdefault(user_id, []).append(fact)
        self._write(data)

    def get_facts(self, user_id: str) -> List[str]:
        """返回指定用户事实列表的副本。"""
        return list(self._read().get(user_id, []))

    def forget(self, user_id: str, index: int) -> str:
        """删除并返回从 1 开始编号的事实；序号无效时触发 IndexError。"""
        data = self._read()
        facts = data.get(user_id, [])
        if index < 1 or index > len(facts):
            raise IndexError("fact index is out of range")
        forgotten = facts.pop(index - 1)
        if not facts:
            data.pop(user_id, None)
        self._write(data)
        return forgotten
```

文件不存在时 `_read` 返回空映射；非法 JSON 或不符合“用户 ID 到字符串列表”的结构会抛出 `MemoryStorageError`，不会被当成空文件覆盖。写入使用同目录临时文件并以 `os.replace` 替换目标文件，避免留下半截 JSON：

```python
with tempfile.NamedTemporaryFile(
    mode="w", encoding="utf-8", dir=self.path.parent, delete=False
) as temporary_file:
    temporary_path = Path(temporary_file.name)
    json.dump(data, temporary_file, ensure_ascii=False, indent=2)
    temporary_file.write("\n")
os.replace(temporary_path, self.path)
```

### 长期事实如何进入请求

请求构造时有两个不同的查找键：当前 `user_id` 选择跨 Session 保存的长期事实，当前活动 `session_id` 选择本会话的短期历史。ContextBuilder 先把程序指令、背景事实和本轮输入做成基础消息，入口再把短期历史插在 system 与当前 user 之间：

```python
facts = long_term_memory.get_facts(user_id)
user_facts = ""
if facts:
    user_facts = "\nUser facts:\n" + "\n".join(
        f"- {fact}" for fact in facts
    )
context_builder = ContextBuilder(
    instructions=CUSTOMER_SUPPORT_INSTRUCTIONS,
    background="Support hours are Monday to Friday, 9 AM to 5 PM." + user_facts,
)
base_messages = context_builder.build_messages(command)
messages = [
    base_messages[0],
    *memory.get_history(active_session.session_id),
    base_messages[1],
]
answer = ModelClient(settings).complete(messages)
memory.append_turn(active_session.session_id, command, answer)
```

`/remember` 命令才会调用 `long_term_memory.remember(user_id, fact)` 写入事实；普通问题只读取事实，不会自动保存新事实。合成后的请求包含当前用户事实和当前 Session 历史，但 user_id、session_id 两个标识本身都不进入模型消息。成功回答后只追加到短期 Memory；长期事实仍需用户显式管理。

## 课程递进与边界

本课唯一代码起点是 Lesson 11，保留 Session 路由、短期历史、ContextBuilder 和 ModelClient；新增由用户显式管理、按 user_id 隔离并跨 Session 持久化的事实。它解决稳定偏好在新会话中需要重复输入的问题，但不自动从对话中提取事实。

## 总结

长期 Memory 回答“这个用户明确要求长期保留什么”。它与当前 Session 的短期对话历史使用不同的键、来源和生命周期，二者只在构造本次模型请求时汇合。
