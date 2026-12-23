# 任务清单：lesson-24-agent-skills

状态：已验证

## 规格与计划

- [x] 将课程定位为扩展课，并在 `LESSONS.md` 中登记 Lesson 15 为唯一直接演化父课。
- [x] 区分经验记录、Skill 包、工具发现和 MCP 的职责边界。
- [x] 定义元数据发现、严格选择、selected-only 渐进加载和可观察验收标准。

## 实现

- [x] 从 Lesson 15 选择性复制所需模块，省略经验记忆模块。
- [x] 实现 Skill frontmatter 数据契约、仅元数据发现和路径验证。
- [x] 实现 LLM Skill selector 和严格的名称/null 响应校验。
- [x] 创建 shipping-status Skill 包及其参考资料。
- [x] 将 Skill 选择/加载编入父课 PlanningAgent 与工具执行完整流程。
- [x] 增加 registry、selector、上下文隔离和 mock LLM 集成测试。
- [x] 编写 README、DESIGN_NOTES 和启动/环境配置说明。

## 验证

- [x] 在本课自己的 `.venv/` 中运行所有离线测试。
- [x] 验证选择请求不含 Skill 正文/资源、规划请求只含所选包内容。
- [x] 验证无效选择/资源引用失败时不执行工具。
- [x] 验证启动脚本语法、执行权限、无配置退出行为和 ignored 环境路径。
- [x] 记录实际验证命令与结果；不触发真实 API 请求。

## 验证记录

- 命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -q`（Lesson 24 目录）。
- 结果：57 项离线测试通过，包含父课模型/日志/规划/工具回归及 Skill registry、selector 和端到端流程。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git check-ignore .local/.env lessons/lesson-24-agent-skills/.venv/`、`git diff --check`。
- 结果：脚本语法、执行权限、忽略规则和差异格式检查通过。
- 命令：在无 `.local/.env` 的临时仓库副本运行 `./run.sh`；在本地配置环境运行 `./run.sh </dev/null`。
- 结果：前者自动准备环境后因缺少 `LLM_API_KEY`/`LLM_MODEL` 以状态码 2 退出；后者将 EOF 作为输入错误以状态码 2 退出；两者均未发出模型请求。系统 Python 缺少 ensurepip，但本课无第三方依赖，启动脚本支持回退，测试使用可用的课程解释器运行。
- 真实模型 API：未调用。
