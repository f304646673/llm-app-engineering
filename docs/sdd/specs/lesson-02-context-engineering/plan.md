# Lesson 02 计划：上下文工程

## 起点

- 前一课：`lesson-01-minimal-call`。
- 复制 `app/config.py`、`app/model/` 和 Lesson 01 通用 `app/console.py`，保持请求协议并沿用实时流程日志。

## 设计

- 添加 `app/context/ContextBuilder`，负责 system 指令、可选背景和当前用户输入。
- 添加本课 `main.py`，先调用 Builder，再调用继承的 ModelClient。
- 沿用 Lesson 01 `app/console.py`；ModelClient 统一展示 ContextBuilder 生成的实际请求上下文与模型响应，传输 envelope 不作为 INFO 流程日志。
- 添加 `DESIGN_NOTES.md` 解释 ContextBuilder 的增量职责和继承的数据契约。
- 将客服示例 system 指令抽为常量，要求中文回复超过 100 个汉字，并测试该要求进入 system 消息。
- 保持既有环境变量约定、独立虚拟环境、启动脚本和离线测试。

## 增量演进

上下文组装作为新模块加入。模型客户端仍接收 role/content 消息列表，不感知 Prompt 或业务背景的来源。

## 验证计划

- 添加 ContextBuilder 针对性测试。
- 验证示例 prompt 的长度指令被组装到 system 消息；不对模型实际输出长度做硬性断言。
- 保留并运行 Lesson 01 的模型/配置测试。
- 验证上下文先于调用、响应随后输出；TTY 颜色/flush、非 TTY 无 ANSI 和凭据不泄露。
- 有凭据时才执行真实 API 启动冒烟测试。