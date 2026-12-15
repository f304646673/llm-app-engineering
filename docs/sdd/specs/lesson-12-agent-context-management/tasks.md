# 任务清单：lesson-12-agent-context-management

状态：已验证

## 规格与计划

- [x] 明确上下文预算、状态保留、超限行为和验收标准。
- [x] 记录从 Lesson 11 增量复制的实现计划。

## 实现

- [x] 创建独立 Lesson 12 快照和 Agent 上下文管理器。
- [x] 在规划执行器中接入压缩并展示压缩统计。
- [x] 在每次 LLM 调用前同步展示管理器准备后的完整上下文消息及拼接顺序。
- [x] 验证首轮/后续上下文与计划、工具观察事件实时有序输出，TTY 颜色和 flush 正确且没有事后轨迹回放。
- [x] 添加未超限、压缩、保留事实和超限失败测试。
- [x] 编写 README 与 DESIGN_NOTES。
- [x] 更新 README 示例，展示压缩后的实际上下文和实时流程事件。
- [x] 支持运行时查询和更新 Agent 上下文预算，并验证合法与非法输入。
- [x] 更新 README，说明 `/context-budget` 命令以及无需重启即可影响后续 `/plan`。

## 验证

- [x] 运行本课完整离线单测。
- [x] 检查启动脚本语法、可执行权限和 Git 忽略规则。
- [x] 记录本次变更的验证命令与结果。

## 验证记录

- `PYTHONPATH=. python3 -m unittest discover -s tests -q`：61 项通过。
- Lesson 11 回归：同一命令，56 项通过。
- Lesson 11–13 的 `bash -n run.sh` 与 `test -x run.sh`：通过。
- `printf 'smoke-user\n/quit\n' | env LLM_API_KEY=test-key LLM_MODEL=test-model ./run.sh`：本课正常启动并退出。
- `git check-ignore` 检查三课 `.venv/` 路径和 `.local/.env`：均被忽略。
- 结果：上下文压缩后实际待发消息在每次模型调用前逐条输出；本课及 Lesson 11 全量单测、启动冒烟通过。容器缺少 `python3-venv`/`ensurepip`，按规则使用系统 Python。
- 本次动态预算变更：`PYTHONPATH=. python3 -m unittest discover -s tests -q`：64 项通过。
- 本次启动脚本检查：`bash -n run.sh && test -x run.sh`：通过；`git diff --check`：通过。
- 结果：`/context-budget` 可查询当前值，带正整数时同步更新当前进程环境变量和后续规划预算；非法参数保留原值。