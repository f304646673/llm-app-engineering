# Lesson 12: 长期 Memory：跨会话事实

## 需求引子

Lesson 11 的对话历史只属于某个 Session，结束后就消失。用户明确提出的语言、格式等稳定偏好，需要在新 Session 继续生效。

## 核心原理

```mermaid
flowchart TD
	remember["用户执行 /remember 并提供事实"] --> save_fact["长期 Memory 按 user_id 写入 JSON 文件"]
	question["用户在新 Session 提出问题"] --> load_short["短期 Memory 按 session_id 读取近期对话"]
	question --> load_long["长期 Memory 按 user_id 读取已保存事实"]
	load_short --> context["ContextBuilder 将历史、事实和问题填入模型消息"]
	load_long --> context
	context --> request["ModelClient 将上下文发送给大模型"]
	request --> success{"模型是否成功返回回答？"}
	success -- "是" --> display["主程序显示回答"]
	display --> append["短期 Memory 追加本轮问答"]
	append --> load_short
	success -- "否" --> discard["报告失败，不写入未完成对话"]
```

长期事实只由 `/remember` 显式保存；`/memory` 查看，`/forget <index>` 删除。JSON 文件通过临时文件原子替换。长期事实按 user_id 保存，短期历史仍按 Session ID 存储。

## 模块与目录

- `app/memory/short_term.py`：从 Lesson 11 复制，保持 Session 内近期消息。
- `app/memory/long_term.py`：本课新增的 JSON 长期事实存储。
- `main.py`：提供记忆命令，并将当前用户事实加入 system context。
- 其余 Session、Context 和 Model 模块沿用前课快照。

## 运行和测试

```bash
cd lessons/lesson-12-long-term-memory
python -m venv .venv
./run.sh
```

长期事实保存在本课 `.local/long_term_memory.json`，仅由当前用户明确提供。运行真实对话需配置仓库根目录 `.local/.env` 中的模型参数；将示例占位符替换为自己的值，每项单独一行。离线测试：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 与前后课程

本课复制 Lesson 11，并在 Session 内历史之外增加按用户跨 Session 保留的事实。两种 Memory 的存储键、内容来源和生命周期不同。共享产品文档检索由另一条扩展分支 Lesson 13 处理；它从 Lesson 01 起步，不是本课的代码后继，也不把公共知识存入用户事实。

## 使用步骤与预期结果

1. 在仓库根目录 `.local/.env` 配置 `LLM_API_KEY` 和 `LLM_MODEL`，然后启动：

	 ```bash
	 cd lessons/lesson-12-long-term-memory
	 python -m venv .venv
	 ./run.sh
	 ```

2. 输入用户 ID，保存一个明确偏好，查看它，然后新建 Session：

	 ```text
	 User ID: customer-001
	 [<session-a>] > /remember Please use concise replies.
	 Saved fact.
	 [<session-a>] > /memory
	 Saved facts:
		 1. Please use concise replies.
	 [<session-a>] > My order is blue and arrived today.
	 Assistant: ...
	 [<session-a>] > /new
	 [<session-b>] > /memory
		 1. Please use concise replies.
	 [<session-b>] > Please use my saved preference. What are the support hours?
	 Assistant: ...
	 [<session-b>] > /quit
	 ```

预期新 Session 的 `/memory` 仍能列出偏好，该用户的模型请求也会包含这条事实；上一 Session 的普通对话不会进入新 Session 的短期历史。回答文本由模型生成，可能不同。若换一个 user_id，`/memory` 应为空。这些步骤分别展示长期记忆跨 Session 保留、短期历史不跨 Session、事实不跨用户。

Lesson 11 的短期 Memory 以 `session_id` 为键，关闭或切换会话后不共享；本课新增以 `user_id` 为键、经明确命令写入 JSON 文件的长期事实。把两种状态并列验证，可以说明它们来源、作用范围和生命周期不同；公共产品资料不属于用户事实，将由 Lesson 13 的检索处理。

## 流程日志

每次请求前按顺序逐条以青色 `[LLM上下文]` 显示当前用户的长期事实、Session 历史和当前输入，模型返回后立即以绿色 `[LLM响应]` 显示抽取出的文本；不会把其他 user_id 的事实放入该请求。其他执行事件使用洋红色 `[流程]`。TTY 下逐条刷新，重定向时无 ANSI；API Key 会遮盖。

## 本课边界

事实不会自动提取或推断；JSON 文件适合单进程教学示例，不处理并发写入、数据库迁移或语义检索。