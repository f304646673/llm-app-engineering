# 任务清单：lesson-15-agent-experience-memory

状态：已完成

## 规格与计划

- [x] 确认需求、非目标和验收标准。
- [x] 记录 Lesson 07 唯一父课、Lesson 12 持久化契约参考及选择性继承计划。

## 实现

- [x] 从 Lesson 07 选择性建立独立课程快照。
- [x] 实现已验证经验的数据模型、关键词检索和原子持久化。
- [x] 将匹配经验注入实际模型上下文，并仅在任务成功后保存经验。
- [x] 补充 README、DESIGN_NOTES、入口和离线测试。
- [x] 将最高相关经验工具顺序接入 PlanningAgent 的计划步骤选择；匹配时优先执行，不匹配时记录并回退。
- [x] 增加离线对照测试，证明经验改变工具轨迹、当前参数仍来自模型计划且不匹配时不阻断。
- [x] 更新 README 与 DESIGN_NOTES，说明经验如何实质影响执行及其回退边界。
- [x] 将一个 PlanProposal 的所有步骤按序执行，在计划批次结束后再请求模型。
- [x] 实现结构化前序工具结果引用，并在工具失败/引用缺失时停止批次并反馈。
- [x] 更新经验顺序偏好，在完整批次中稳定重排匹配步骤、保留当前计划参数并保护数据依赖顺序。
- [x] 增加多步引用、无额外中间请求、依赖失败停止及经验顺序冲突回退的离线测试。
- [x] 同步模型指令、工具说明、README 和 DESIGN_NOTES 中的计划/引用契约。
- [x] 与新的 Lesson 07 父课快照对齐：移除 AgentContextManager、字符预算入口/结果字段及压缩专属测试。
- [x] 更新谱系说明，明确 Lesson 06 的压缩能力不是本课继承项；保留 ContextBuilder 和经验/反馈流程。
- [x] 重跑全套离线测试、入口与忽略规则验证，并记录本次谱系同步结果。

## 验证

- [x] 运行本课离线单元测试。
- [x] 验证相似任务上下文包含经验、不相关任务不包含经验。
- [x] 验证启动脚本、忽略规则和本地存储路径。
- [x] 在下方记录实际命令和结果。

## 验证记录

- 命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- 命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -q`
- 结果：45 项测试通过（包含经验存储/多次运行集成、有无经验的执行轨迹对照、多步结果引用、失败反馈及依赖顺序保护）。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git check-ignore -v .local/experiences.json ../../.local/.env`
- 结果：启动脚本语法和权限正确；本地经验文件和共享配置均被忽略。
- 命令：隔离复制 `run.sh` 并运行缺配置分支；在测试中连续运行相似及不相关任务。
- 结果：缺配置提示通过；相似任务收到已验证经验，不相关任务未注入经验；经验段不含原任务订单号。
- 环境说明：当前系统缺少可用 `venv` 支持，`run.sh` 按仓库约定回退系统 Python。未使用本地真实凭据发起模型请求。
- 命令：`get_errors` 检查 Lesson 15 修改的 Python 文件；`git diff --check -- docs/sdd/specs/lesson-15-agent-experience-memory lessons/lesson-15-agent-experience-memory`
- 结果：未发现 Python 错误；diff 检查通过。
- 命令：`PYTHONPATH=. .venv/bin/python -m unittest tests.test_planning.PlanningAgentTests.test_experience_preference_preserves_tool_result_dependencies -v`
- 结果：经验顺序与工具结果依赖冲突时保留模型计划顺序；下游参数使用前序工具实际返回值，测试通过。