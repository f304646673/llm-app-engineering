# 任务清单：lesson-06-agent-context-management

状态：已验证

## 规格与计划

- [x] 明确上下文预算、状态保留、超限行为和验收标准。
- [x] 将 Lesson 05 登记为唯一代码起点，记录选择性继承计划。

## 实现

- [x] 从 Lesson 05 选择性继承规划、上下文、模型、输出、工具和日志模块。
- [x] 移除 Session、Memory、RAG、Workflow 及无关 Loop 代码和测试。
- [x] 将交互改为独立任务输入，同时保留 `/context-budget` 运行时设置流程。
- [x] 更新 README、DESIGN_NOTES 和单次规划入口测试。

- [x] 创建独立 Lesson 06 快照和 Agent 上下文管理器。
- [x] 在规划执行器中接入压缩并展示压缩统计。
- [x] 在每次 LLM 调用前同步展示管理器准备后的完整上下文消息及拼接顺序。
- [x] 验证首轮/后续上下文与计划、工具观察事件实时有序输出，TTY 颜色和 flush 正确且没有事后轨迹回放。
- [x] 添加未超限、压缩、保留事实和超限失败测试。
- [x] 编写 README 与 DESIGN_NOTES。
- [x] 更新 README 示例，展示压缩后的实际上下文和实时流程事件。
- [x] 支持运行时查询和更新 Agent 上下文预算，并验证合法与非法输入。
- [x] 更新 README，说明 `/context-budget` 命令以及无需重启即可影响后续独立任务。
- [x] 为每次上下文预算检查增加实际字符数/预算日志，并解释压缩触发原因和结构化保留策略。
- [x] 增加离线测试，验证未触发与触发日志的内容及其相对模型调用的顺序。
- [x] 更新 README 与 DESIGN_NOTES，说明默认阈值下短任务通常不压缩，以及如何观察真实压缩事件。

## 验证

- [x] 运行本课完整离线单测及 Lesson 05 父课回归。
- [x] 检查启动脚本语法、可执行权限和 Git 忽略规则。
- [x] 记录本次迁移的验证命令与结果。
- [x] 运行 Lesson 06 离线测试并记录新日志验收结果。

## 验证记录

- `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`：35 项通过；覆盖未触发预算日志、压缩触发说明及请求前顺序。
- 固定订单追踪假模型预算演示：预算 1535 字符时触发 1 次压缩，1545 -> 1525 字符。
- Lesson 05 父课回归：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`，24 项通过。
- `bash -n run.sh && test -x run.sh`：通过；预算查询/更新/非法输入/退出烟雾检查通过。
- `git check-ignore -v .local/.env lessons/lesson-06-agent-context-management/.venv`：共享配置与虚拟环境均被忽略。