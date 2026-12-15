# 任务清单：lesson-11-agent-planning

状态：已验证

## 规格与计划

- [x] 明确计划协议、逐步执行、重规划和离线验收标准。
- [x] 记录从 Lesson 10 复制并保持既有流程的计划。

## 实现

- [x] 创建独立 Lesson 11 快照和规划模块。
- [x] 将 `/plan` 接入 CLI，显示计划、工具观察和最终摘要。
- [x] 添加规划协议、重规划、步数限制及入口离线测试。
- [x] 在每次 LLM 调用前同步展示完整上下文消息及拼接顺序。
- [x] 验证规划/工具阶段事件实时有序输出、TTY 颜色和 flush，并确认没有事后轨迹回放或凭据/传输封装输出。
- [x] 编写 README、DESIGN_NOTES 和启动脚本说明。
- [x] 更新 README 交互示例，展示首轮上下文及实时计划/工具事件。

## 验证

- [x] 运行本课完整离线单测。
- [x] 检查启动脚本语法、可执行权限和 Git 忽略规则。
- [x] 记录本课验证命令与结果。

## 验证记录

- `PYTHONPATH=. python3 -m unittest discover -s tests -q`：56 项通过。
- `bash -n run.sh && test -x run.sh`：通过。
- `printf 'smoke-user\n/quit\n' | env LLM_API_KEY=test-key LLM_MODEL=test-model ./run.sh`：正常启动并退出。
- `git check-ignore lessons/lesson-11-agent-planning/.venv/bin/python .local/.env`：本地配置与虚拟环境规则均生效。
- 结果：模型调用前逐条输出实际上下文及顺序，TTY 彩色流程事件立即 flush；完整离线测试与启动冒烟通过。容器缺少 `python3-venv`/`ensurepip`，因此按规则使用系统 Python。