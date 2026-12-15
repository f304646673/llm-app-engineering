# 实施计划：lesson-09-loop-engineering

## 起点

- 前一课快照：`lessons/lesson-08-function-calling`。
- 必须保持的现有接口/模块：单次工具请求协议、ToolRegistry、Context/Memory/Session/Retriever、最终 SupportResponse 和 ModelClient。

## 设计

- 新增模块：`app/loop/engine.py`，负责有限步数内反复请求模型、分发工具和收集结果。
- 入口和用户流程：由 Loop 处理一条普通用户输入；ModelClient/ToolRegistry 在实际边界实时输出每轮事件，入口只展示并保存最终结构化答复和步数摘要。
- 数据流：messages -> model turn -> tool call -> result message -> next turn，直到 final 或 max_steps。
- 配置与依赖：标准库；新增 `lookup_shipment` 示例工具。

## 增量演进

从 Lesson 08 复制快照。将入口中手工编排的一次工具调用提升为 AgentLoop；工具请求和结果数据契约保持稳定，只增加物流工具和最大步数控制。

## 风险与决定

- Loop 必须有默认且可配置的正整数模型决策轮数上限，最终答复轮也计入上限，防止无界调用。
- 如果最后允许的轮次仍请求工具，不执行无法回传结果的请求，不伪造最终答复，也不把中间工具消息写入用户对话历史。

## 通用实时流程日志

- AgentLoop 继续通过继承的 ModelClient 和 ToolRegistry 边界产生日志；不在循环末尾重复打印轨迹。
- 测试多轮上下文、模型响应、工具调用/结果的先后与每轮消息一致，并覆盖 TTY/非 TTY、flush 和凭据脱敏。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 启动脚本/运行检查：`bash -n run.sh`，并以 `/quit` 检查前台交互退出。
- 如修改继承行为，需要执行的前序课程回归测试：Lesson 08 离线单测。