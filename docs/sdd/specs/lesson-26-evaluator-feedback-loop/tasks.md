# 任务清单：lesson-26-evaluator-feedback-loop

状态：已完成

## 规格与计划

- [x] 在 `spec.md` 中确认范围和验收标准。
- [x] 在 `plan.md` 中记录增量实现方案。
- [x] 确认 `LESSONS.md` 中恰好登记唯一父课 Lesson 07。

## 实现

- [x] 从 Lesson 07 选择性复制独立运行所需模块。
- [x] 定义结构化 evaluator 协议、固定 rubric 与 schema 校验。
- [x] 实现有界生成→评估→修订循环和最终本地校验。
- [x] 添加离线成功、耗尽、协议错误、最终校验失败与调用错误测试。
- [x] 验证各模型请求/响应和流程日志契约、凭据脱敏。
- [x] 添加入口、前台启动脚本、README、DESIGN_NOTES 和 requirements。
- [x] 与新的 Lesson 07 父课快照对齐：移除 AgentContextManager、上下文预算配置/错误及压缩专属测试。
- [x] 更新谱系说明，明确保留 ContextBuilder、有限反馈与 evaluator 流程，不继承 Lesson 06 压缩。
- [x] 重跑本课和 Lesson 07 全套离线测试、demo 与启动检查，并记录本次结果。

## 验证

- [x] 在本课环境中运行单测（当前环境无 venv 支持，使用 system Python）。
- [x] 验证 `--demo`、启动脚本语法/权限和无网络调用。
- [x] 运行 Lesson 07 父课回归。
- [x] 确认本地密钥与虚拟环境仍被 Git 忽略。
- [x] 在下方记录实际命令和结果。

## 验证记录

- 命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -q`（Lesson 26）；同一命令在 Lesson 07 和 Lesson 15 运行；`bash -n run.sh`、`test -x run.sh`、`./run.sh --demo`、`git check-ignore -v .local/.env lessons/lesson-26-evaluator-feedback-loop/.venv`、`git diff --check`。
- 结果：Lesson 26 41 项、Lesson 07 36 项、Lesson 15 45 项通过；离线演示完成规划、独立评估和最终校验；三课启动脚本语法正确且可执行；密钥/虚拟环境路径被忽略；diff 检查通过。
