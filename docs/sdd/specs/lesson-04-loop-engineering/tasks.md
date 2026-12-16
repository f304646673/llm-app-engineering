# 任务清单：lesson-04-loop-engineering

状态：已验证

## 规格与计划

- [x] 确认循环协议、步数限制和验收标准。
- [x] 记录从 Lesson 03 增量演进的实现计划。

## 实现

- [x] 从 Lesson 03 选择性继承 Tool Use、上下文、模型、输出和日志模块。
- [x] 新增有界 AgentLoop 与物流工具，移除 Session、Memory、RAG 代码和测试。
- [x] 将多步调用、工具结果回传和 final 校验接入单次任务入口。
- [x] 更新离线循环/集成测试、README 与 DESIGN_NOTES。

## 验证

- [x] 在本课 `.venv/` 运行离线单测及 Lesson 03 回归。
- [x] 检查 `run.sh` 语法、可执行权限和单次任务入口行为。
- [x] 确认本地配置与虚拟环境仍被忽略。
- [x] 记录本课 README 的承接、当前目标、下一课缺口。

## 补充任务：统一流程日志

- [x] 继承 `app/console.py`、ModelClient 和 ToolRegistry 日志边界，逐轮实时呈现真实上下文、响应和工具事件。
- [x] 更新测试验证多轮事件顺序及后续请求对工具结果的使用，覆盖 TTY/非 TTY、flush 和凭据。
- [x] 避免循环结束后的详细轨迹回放与实时日志重复。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- 命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- 结果：26 项通过；Lesson 03 父课全量测试 22 项通过；`bash -n run.sh`、`test -x run.sh`、空输入启动退出码及 `.local/`、`.venv/` 忽略检查通过。