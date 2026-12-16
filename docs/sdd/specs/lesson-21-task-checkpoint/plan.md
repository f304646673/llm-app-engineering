# 实施计划：lesson-21-task-checkpoint

## 起点

- 课程定位：扩展：持续执行。
- `LESSONS.md` 中登记的代码起点：Lesson 06。
- 唯一直接演化父课：Lesson 06。
- 选择理由：Lesson 06 具有逐步修订计划、真实工具观察和有界上下文，是保存/恢复长任务执行态所需的最小完整流程。
- 必须保持：`PlanningAgent` 的模型协议、工具顺序执行和过程日志边界。
- 选择性复制 Lesson 06 必需的配置、模型、上下文、工具、输出及规划模块；不复制 Session、RAG 或 Workflow 支线。

## 设计

- 新增 `app/checkpoint/store.py`：校验 checkpoint 数据契约、原子保存/加载和状态转换。
- 扩展规划循环：保存实际消息、计划和已完成工具观察；恢复从 checkpoint 上的 messages 与执行计数继续。
- checkpoint 在工具观察进入消息列表后、下一模型调用前提交；final 后标记 completed。
- 测试使用临时目录和 fake model；离线演示用同一 fake model 展示暂停与重启恢复，统计工具只执行一次。

## 增量演进

仅从 Lesson 06 选择性复制源码，不借用 Lesson 16 的实现；task ID 使用本课明确的数据字段即可。Lesson 16 契约可作为接口参考，Lesson 20 经验是未来任务知识，不能并入当前任务 checkpoint。必须改造规划引擎，因为状态在其内部循环中产生；入口仅负责提供 checkpoint store 与演示策略。

## 通用流程日志

沿用父课 `app/console.py`、`ModelClient.complete()` 和工具执行边界的真实事件；checkpoint 事件使用 `print_process`，不重放历史事件。继续验证请求/响应 body、TTY 颜色与 flush、非 TTY 无 ANSI、凭据遮盖。

## 风险与决定

- 状态文件落盘与外部工具副作用不是一个事务；checkpoint 只能保证从已提交边界恢复，不能宣称外部动作 exactly-once。
- 同一 task ID 只表示恢复同一任务；不允许用新任务覆盖旧 checkpoint。
- 未完成状态和 completed 状态明确分开，避免误恢复终态任务。

## 验证计划

- 针对性测试验证真实工具观察被恢复、工具计数不增加、完成任务拒绝恢复。
- 运行全课离线 unittest、无凭据演示、`bash -n run.sh`、`test -x run.sh`、`git diff --check` 和 Git 忽略规则检查。
