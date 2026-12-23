# 任务清单：lesson-23-dynamic-agent-orchestration

状态：已验证

## 规格与计划

- [x] 在 `LESSONS.md` 登记 Lesson 23，并指定 Lesson 22 为唯一直接演化父课。
- [x] 明确动态编排与固定委派、工具发现、MCP 的范围边界。
- [x] 定义有界任务图、Worker 白名单、依赖引用和可观察验收标准。

## 实现

- [x] 从 Lesson 22 选择性复制 config/console/context/model/task/tools/worker 模块。
- [x] 实现 Worker 能力目录及 Manager task-plan 协议解析和整图校验。
- [x] 实现串行依赖调度、handoff 引用解析、失败 skip 和安全聚合。
- [x] 创建一任务/两任务两种确定性 demo 场景。
- [x] 增加动态分解、输入来源、非法图不执行、Worker 限制和聚合离线测试。
- [x] 编写 README 与 DESIGN_NOTES，说明唯一父课、继承/省略模块、运行命令和路线分支。

## 验证

- [x] 在本课 `.venv/` 运行完整离线 unittest。
- [x] 在 Lesson 22 父课目录重跑既有离线测试。
- [x] 验证 demo 两种目标产生不同的有效执行轨迹。
- [x] 验证启动脚本语法/权限、缺少配置退出、`.local/.env`/`.venv` ignore 与 `git diff --check`。
- [x] 记录确切命令和结果；不触发真实 API。

## 验证记录

- Lesson 23：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v` — 19 项通过。
- Lesson 22：`PYTHONPATH=. python3 -m unittest discover -s tests -v` — 10 项通过。
- 演示：`./run.sh --demo` — 订单单 Worker 与物流双 Worker 依赖场景均完成。
- 启动与仓库：`bash -n run.sh`、`test -x run.sh`、`git check-ignore -v .venv/ ../../.local/.env`、`git diff --check` — 均通过。
- 配置边界：`test_default_mode_reports_missing_model_configuration` mock 缺失配置，验证返回码 2；未调用真实 API。
- 结果：Lesson 23 使用独立 `.venv`；未引入第三方依赖；Python 静态诊断无错误。
