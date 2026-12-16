# 任务清单：lesson-05-agent-planning

状态：已验证

## 规格与计划

- [x] 明确计划协议、逐步执行、重规划和离线验收标准。
- [x] 记录从 Lesson 04 选择性继承并只增加规划能力的计划。

## 实现

- [x] 从 Lesson 04 选择性继承 Context、Model、Output、Tool 与日志模块。
- [x] 将入口收敛为单次规划任务，并移除 Session、Memory、RAG、Workflow 及无关 Loop 模块。
- [x] 保留规划协议、重规划、步数限制和实时日志测试，更新入口集成测试。
- [x] 更新 README 与 DESIGN_NOTES，说明唯一父课、最小差异和可观察结果。

## 验证

- [x] 运行本课完整离线单测及 Lesson 04 父课回归。
- [x] 检查启动脚本语法、可执行权限和 Git 忽略规则。
- [x] 记录本课验证命令与结果。

## 验证记录

- `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`：24 项通过。
- Lesson 04 父课回归：26 项通过。
- `bash -n run.sh && test -x run.sh`：通过；空输入启动以预期状态码 2 退出。
- `git check-ignore -v .local/.env lessons/lesson-05-agent-planning/.venv`：共享配置与虚拟环境均被忽略。