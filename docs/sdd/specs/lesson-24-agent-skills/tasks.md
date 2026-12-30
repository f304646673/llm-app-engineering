# 任务清单：lesson-24-agent-skills

状态：已验证

## 规格与计划

- [x] 将课程定位为扩展课，并在 `LESSONS.md`、规格和计划中登记 Lesson 04 为唯一直接演化父课。
- [x] 将 Lesson 24 范围收窄为本地 Skill 包定义、发现、选择和按需加载。
- [x] 定义元数据发现、严格选择、selected-only 渐进加载和可观察验收标准。

## 实现

- [x] 从 Lesson 04 选择性复制有界工具循环及所需上下文、模型、输出和工具模块。
- [x] 移除原有显式 PlanningAgent、计划协议和最终来源集合门槛。
- [x] 实现 Skill frontmatter 数据契约、仅元数据发现和路径验证。
- [x] 实现 LLM Skill selector 和严格的名称/null 响应校验。
- [x] 创建 shipping-status Skill 包及其参考资料。
- [x] 将 Skill 选择/加载接入 Lesson 04 AgentLoop，并验证前序观察进入后续请求。
- [x] 更新离线集成测试，使流程使用 Lesson 04 的 tool_call/final 协议。
- [x] 更新 README 与 DESIGN_NOTES，并新增 COURSE_GUIDE.md。

## 验证

- [x] 在本课环境运行全套离线测试并确认 Lesson 04 循环及 Skill 流程回归通过。
- [x] 验证选择请求不含 Skill 正文/资源、循环请求只含选中包内容。
- [x] 验证无效选择/资源引用失败时不执行工具。
- [x] 验证启动脚本语法、执行权限和 ignored 环境路径；未移动或覆盖已有根 `.local/.env` 来运行缺配置场景。
- [x] 更新验证记录，不触发真实 API 请求。

## 验证记录

验证结果：`python -m unittest discover -s tests -v` 在 Lesson 24 目录运行通过（35 项）；`bash -n run.sh`、`test -x run.sh`、`git check-ignore .local/.env .venv/` 和 `git diff --check` 均通过。Python 诊断未发现错误。离线测试全部 mock 模型，没有请求真实 API。仓库已有根 `.local/.env`，为保护现有本地配置，没有移动或覆盖它来实测 `run.sh` 缺配置分支；该分支的检查逻辑已核读。
