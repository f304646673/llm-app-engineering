# Lesson 00 计划：大模型 API 调用

## 起点

- 前一课：无，本课定义最初的可运行快照。
- 模型请求通过 `app/model/ModelClient` 封装。

## 设计

- `app/config.py`：校验环境变量配置。
- `app/model/client.py`：使用标准库 `urllib` 和 JSON。
- `main.py`：处理一次终端输入和一次模型回答，并通过 `LLM_LOG_LEVEL` 配置日志。
- `COURSE_GUIDE.md`：面向零基础博客读者，以请求体和返回体解释一次模型网络调用、核心数据结构和关键代码；文章标题直接表达本课主题，不使用通用系列名；不改运行代码。
- `run.sh`：加载 `.local/.env`，并通过 `exec` 保持前台进程行为。
- 新增通用 `app/console.py`，在 ModelClient 调用边界按序输出实际上下文和抽取后的模型文本；TTY 着色并 flush，重定向时纯文本。
- `DESIGN_NOTES.md`：说明新增模块、请求/响应数据结构、适配器边界和能力限制。

## 增量演进

本课定义初始 `app/` 结构。后续课程复制此结构，不因无关功能修改模型客户端。

## 通用实时流程日志

- 新增 `app/console.py`，作为后续快照继承的通用输出层；ModelClient 调用前逐条输出实际 role/content，响应文本返回后即时输出。
- 传输 payload 从 INFO 流程日志中移除；若保留诊断仅用 DEBUG 且脱敏。
- 测试上下文/响应顺序、TTY 颜色和 flush、非 TTY 无 ANSI、凭据不泄露。

## 验证计划

- 在 `tests/test_model.py` 中 mock API 调用。
- 使用离线测试验证真实上下文先于调用、模型文本随后显示、TTY 颜色/flush、非 TTY 无 ANSI 和 API Key 遮盖。
- 在本课虚拟环境运行单测并检查启动脚本。
- 对照 `main.py`、`app/config.py`、`app/model/client.py` 和 `LESSONS.md` 核对课程讲解中的代码、协议边界及根课定位，并运行 `git diff --check`。