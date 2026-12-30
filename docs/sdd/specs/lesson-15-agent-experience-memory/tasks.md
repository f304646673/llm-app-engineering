# 任务清单：lesson-15-agent-experience-memory

状态：已验证

## 规格与计划

- [x] 确认需求、非目标和验收标准。
- [x] 将 Lesson 05 登记为唯一代码父课，并收窄到逐步规划流程。

## 实现

- [x] 从 Lesson 05 选择性建立独立课程快照，移除反馈重试、批次执行和结果绑定。
- [x] 实现已验证经验的数据模型、关键词检索和原子持久化。
- [x] 将匹配经验注入实际模型上下文，并仅在任务成功后保存经验。
- [x] 补充 README、DESIGN_NOTES、入口和离线测试。
- [x] 将最高相关经验工具顺序接入 PlanningAgent 的计划步骤选择；匹配时优先执行，不匹配时记录并回退。
- [x] 增加离线对照测试，证明经验改变工具轨迹、当前参数仍来自模型计划且不匹配时不阻断。
- [x] 更新 README 与 DESIGN_NOTES，说明经验如何实质影响执行及其回退边界。
- [x] 恢复每轮单工具执行、观察追加和模型重新规划。
- [x] 仅在 final 来源集合与成功工具集合一致时接受并保存经验，不增加自动修正重试。
- [x] 更新 README、DESIGN_NOTES、入口和离线测试，展示经验改变当前规划。
- [x] 同步 Lessons 20/24 的父课契约及下游说明。
- [x] 对齐 README 的复现输入，使订单号变化但措辞一致时可靠命中经验；增加对应离线回归断言。
- [x] 修正经验上下文指导，明确下一轮使用实际观察值，不要求 planner 不支持的引用语法。
- [x] 补充 background 的 system-context 生命周期，并在经验与模型候选冲突后停用本任务后续的程序化顺序优先。

## 验证

- [x] 运行本课离线单元测试。
- [x] 验证相似任务上下文包含经验、不相关任务不包含经验。
- [x] 验证启动脚本、忽略规则和本地存储路径。
- [x] 重新运行全套离线测试、入口与忽略规则验证，并记录本次谱系同步结果。
- [x] 运行 README 输入对照回归和 Lesson 15 全套离线测试。
- [x] 运行多轮候选冲突回归测试，确认旧经验顺序不会在后续轮次重新生效。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -q`（Lesson 15 目录）
- 结果：41 项离线测试通过，覆盖逐步规划、实际观察 handoff、经验检索影响和来源校验失败不落盘。
- 命令：`PYTHONPATH=. python -m unittest discover -s tests -q`（Lesson 20 目录）
- 结果：47 项离线测试通过，治理状态机及继承的经验执行偏好均通过。
- 命令：`PYTHONPATH=. python -m unittest discover -s tests -q`（Lesson 24 目录）
- 结果：45 项离线测试通过，Skill 选择/按需加载及观察驱动逐步规划均通过。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git check-ignore -v .local/experiences.json ../../.local/.env`
- 结果：启动脚本语法和权限正确；本地经验文件和共享配置均被忽略。
- 命令：隔离复制 `run.sh` 并运行缺配置分支；在测试中连续运行相似及不相关任务。
- 结果：缺配置提示通过；相似任务收到已验证经验，不相关任务未注入经验；经验段不含原任务订单号。
- 环境说明：当前系统缺少可用 `venv` 支持，`run.sh` 按仓库约定回退系统 Python。未使用本地真实凭据发起模型请求。
- 命令：`PYTHONPATH=. python -m unittest tests.test_experience.ExperienceStoreTests.test_saves_only_general_terms_and_retrieves_similar_task_after_reload -v`；`PYTHONPATH=. python -m unittest tests.test_feedback.ExperienceFlowTests.test_second_similar_task_receives_saved_experience -v`；`PYTHONPATH=. python -m unittest discover -s tests -q`。
- 结果：README 两条原文仅订单号不同，在空经验库上命中；CLI 流程记录经验工具顺序并将提示加入模型上下文；全套 41 项测试通过。使用系统 Python，未发起真实模型 API 请求。