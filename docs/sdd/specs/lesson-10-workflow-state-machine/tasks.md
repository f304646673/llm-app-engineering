# 任务清单：lesson-10-workflow-state-machine

状态：已验证

## 规格与计划

- [x] 确认退款工作流状态、确定性规则和验收标准。
- [x] 记录在调查阶段复用 Lesson 09 Loop 的实现计划。

## 实现

- [x] 从 Lesson 09 复制独立快照并实现退款状态机。
- [x] 将调查 Loop、确定性政策判断、状态轨迹和结果写入接入主流程。
- [x] 添加离线状态转移/分支/集成测试、README 与 DESIGN_NOTES。

## 验证

- [x] 在本课 `.venv/` 运行离线单测。
- [x] 检查 `run.sh` 语法、可执行权限和启动/退出行为。
- [x] 确认本地配置与虚拟环境仍被忽略。
- [x] 记录本课 README 的承接、当前目标、下一课缺口。

## 补充任务：统一流程日志

- [x] 继承并同步 `app/console.py`、ModelClient 和 ToolRegistry 日志边界，实时呈现工作流中的实际请求、响应与工具事件。
- [x] 更新测试验证状态转移/模型/工具事件顺序及失败可见性，覆盖 TTY/非 TTY、flush 和凭据。
- [x] 避免工作流结束后重复回放详细模型或工具轨迹。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- 命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- 结果：49 项通过，包括模型返回与订单 fixture 冲突的 final 时仍由注册表事实决定；`bash -n run.sh`、启动后 `/quit` 及 Git 忽略检查通过。
- 追加流程日志验证：`PYTHONPATH=. /usr/bin/python3 -m unittest discover -s tests -q` 通过，52 项；`bash -n run.sh`、`test -x run.sh` 通过。