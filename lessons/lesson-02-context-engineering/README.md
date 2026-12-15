# Lesson 02: Context engineering

## 需求引子

Lesson 01 可以把一句话发给模型，但客服还需要稳定的角色、规则和业务背景。当前调用只有用户消息，模型并不知道自己代表谁或应遵守什么要求。

## 核心原理

```mermaid
flowchart LR
	instructions["应用整理角色与回答规则"] --> builder["ContextBuilder 组装消息"]
	background["应用提供业务背景"] --> builder
	user["用户提出本轮问题"] --> builder
	builder --> messages["生成 system 指令和 user 消息"]
	messages --> client["ModelClient 发送消息请求"]
	client --> model["大模型依据指令、背景和问题生成回答"]
	model --> answer["主程序显示回答"]
```

Context builder 负责组装本次请求的上下文；ModelClient 仍只负责传输消息和读取回答，不需要知道这些消息如何产生。

客服示例的 system 指令要求模型用中文回答且正文超过 100 个汉字。与 Lesson 01 只发送 user 消息相比，这可以直观看到应用指令如何影响模型输出；这是提示词要求，不是程序端的长度保证或校验。

本课新增模块、内部消息契约与模型协议边界的详细分析见[设计说明](DESIGN_NOTES.md)。

## 目录

- `app/model/`、`app/config.py`：从 Lesson 01 原样延续的模型调用和配置代码。
- `app/context/`：本课新增的上下文构造模块。
- `main.py`：本课新增的 Context 示例入口。
- `tests/`：保留 Lesson 01 测试，并新增 Context builder 测试。

## 运行

```bash
cd lessons/lesson-02-context-engineering
python -m venv .venv
./run.sh
```

`run.sh` 会加载共享配置，并在当前终端前台启动程序；终端输入输出直接连接到 Python，程序退出后启动脚本也随之结束。

`LLM_LOG_LEVEL` 控制常规诊断日志级别；流程事件始终按实际调用同步输出，格式见下文。

运行离线单测：

```bash
python -m unittest discover -s tests -v
```

## 使用步骤与预期结果

1. 确认仓库根目录 `.local/.env` 已配置模型参数；示例占位符需替换为自己的值，每项单独一行：

	```dotenv
	LLM_API_KEY=your-api-key
	LLM_MODEL=your-model-name
	```
2. 在课程目录启动：

	```bash
	cd lessons/lesson-02-context-engineering
	python -m venv .venv
	./run.sh
	```

3. 输入 `请介绍一下客服支持时间。`。正常时会看到 `Assistant: ...`；指令要求模型用中文并给出较完整的回答，具体措辞由模型决定，长度要求不是程序端校验。

Lesson 01 只发送当前 user 消息；本课把固定角色指令、支持时间背景和当前输入组合成 system/user 消息。这样可以观察 ContextBuilder 改变请求内容，而不改变 ModelClient 的传输职责；本课仍是单次调用，不保存会话状态。

## 流程日志

每次请求前按顺序逐条显示 ContextBuilder 实际生成的 `role/content`，模型返回后立即显示抽取出的文本，不输出供应商传输 envelope。TTY 使用紫色 `[流程]` 并逐条刷新；重定向时为无 ANSI 纯文本。API Key 会遮盖，业务上下文可能含有其他敏感信息。

## 本课边界

本课只组装单次请求，不保存用户或会话状态。Lesson 01 的客户端和配置模块保持不变；新增需求只通过 `app/context/` 和新入口实现。下一课在出现多用户、多段对话需求时，才引入 Session 隔离和生命周期。