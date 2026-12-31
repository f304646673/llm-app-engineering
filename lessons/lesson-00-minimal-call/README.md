# Lesson 00：大模型 API 调用

## 需求引子

先验证应用能否把一条用户消息发送给 LLM，并收到回答。本课只建立模型调用边界，不加入 Prompt 管理、对话历史或工具。

## 核心原理

```mermaid
flowchart LR
	input["用户输入问题"] --> config["主程序读取并校验模型配置"]
	config --> client["ModelClient 将问题组装为请求消息"]
	client --> api["发送 HTTP 请求到大模型 API"]
	api --> generate["大模型根据消息生成文本"]
	generate --> parse["ModelClient 解析响应中的回答文本"]
	parse --> answer["主程序向用户显示回答"]
```

`ModelClient` 使用 Python 标准库 `urllib` 发送 HTTP 请求。默认兼容 OpenAI Chat Completions 格式，服务地址、模型名和 Key 都通过环境变量配置。

模块边界、请求/响应数据结构，以及内部接口与模型供应商协议的区别，见[设计说明](DESIGN_NOTES.md)。

## 目录

- `app/config.py`：读取并校验模型环境变量。
- `app/model/client.py`：发送一次请求并读取文本回答。
- `main.py`：单次命令行调用入口。
- `tests/`：不访问真实 API 的离线单测。

## 运行

```bash
cd lessons/lesson-00-minimal-call
python -m venv .venv
./run.sh
```

`run.sh` 会加载仓库根目录 `.local/.env`，并在当前终端前台运行 Python 程序。输入、输出和 Ctrl+C 都由当前终端直接传递给程序；脚本通过 `exec` 启动，程序退出时启动进程也结束。将下面两项分别填写到 `.local/.env`，并替换示例占位符；`LLM_BASE_URL` 默认是 `https://api.openai.com/v1`，使用其他 OpenAI-compatible 服务时可修改：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

运行离线单测：

```bash
python -m unittest discover -s tests -v
```

本课没有配置真实 API Key 时，程序会显示配置错误；单测仍可完整运行。

## 使用步骤与预期结果

1. 在仓库根目录 `.local/.env` 配置 `LLM_API_KEY` 和 `LLM_MODEL`。
2. 在课程目录创建环境并启动：

	```bash
	cd lessons/lesson-00-minimal-call
	python -m venv .venv
	./run.sh
	```

3. 在 `You:` 提示后输入下面这条具体请求：

	```text
	What does a large language model do? Explain it in one sentence.
	```

	配置和网络正常时会看到 `Assistant: ...`，其中是模型生成的一句话解释；未配置 Key 时会看到配置错误，模型服务不可用时会看到请求失败信息。回答正文由模型生成，每次可能不同。

本课是主线起点，没有前一课可对比。步骤刻意只发送一条 user 消息，用最小流程验证配置、模型请求和文本响应边界。核心主线下一课 Lesson 01 加入 Context；Session 与 Memory 则从 Lesson 01 分出，属于按需选择的扩展课程。

## 流程日志

每次请求前按发送顺序逐条显示实际 `role/content`，上下文使用青色 `[LLM上下文]`；模型返回后立即显示归一文本，使用绿色 `[LLM响应]`。其他执行事件使用洋红色 `[流程]`。TTY 下逐条刷新；重定向时保留标签但不含 ANSI。API Key 会遮盖，其他上下文内容可能含有敏感信息；`LLM_LOG_LEVEL` 只控制常规诊断日志，不关闭流程事件。

## 本课边界

每次启动只发送一条消息。下一课会在不修改本课模型客户端的前提下，新增 Context builder，满足客服需要固定角色、规则和背景的需求。