# 实施计划：lesson-04-loop-engineering

## 起点

- 课程定位：核心主线 Lesson 04。
- `LESSONS.md` 中登记的唯一代码起点：`lessons/lesson-03-function-calling`。
- 必须保持的现有接口/模块：单次工具请求协议、ToolRegistry、ContextBuilder、SupportResponse parser、ModelClient 和 console。
- 不携带 Session、Memory 或 Retriever；仅扩展 ToolRegistry 增加物流工具。

## 设计

- 新增模块：`app/loop/engine.py`，负责有限步数内反复请求模型、分发工具和收集结果。
- 入口和用户流程：由 Loop 处理一条普通用户输入；ModelClient/ToolRegistry 在实际边界实时输出每轮事件，入口展示最终结构化答复和步数摘要。
- 数据流：messages -> model turn -> tool call -> result message -> next turn，直到 final 或 max_steps。
- 配置与依赖：标准库；新增 `lookup_shipment` 示例工具。

## 增量演进

从 Lesson 03 选择性延续快照。将单次工具 runner 替换为 AgentLoop；工具请求和结果数据契约保持稳定，只增加物流工具和最大步数控制，并移除历史 Session、Memory、RAG 模块。

## 风险与决定

- Loop 必须有默认且可配置的正整数模型决策轮数上限，最终答复轮也计入上限，防止无界调用。
- 如果最后允许的轮次仍请求工具，不执行无法回传结果的请求，不伪造最终答复，也不把中间工具消息写入用户对话历史。

## 通用实时流程日志

- AgentLoop 继续通过继承的 ModelClient 和 ToolRegistry 边界产生日志；不在循环末尾重复打印轨迹。
- 测试多轮上下文、模型响应、工具调用/结果的先后与每轮消息一致，并覆盖 TTY/非 TTY、flush 和凭据脱敏。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 启动脚本/运行检查：`bash -n run.sh`、`test -x run.sh`，并以空输入检查前台入口和退出码；成功路径由离线 mock 集成测试覆盖。
- 如修改继承行为，需要执行的前序课程回归测试：Lesson 03 离线单测。