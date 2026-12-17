# 实施计划：lesson-14-workflow-state-machine

## 起点

- 课程定位：扩展课程 Lesson 14。
- `LESSONS.md` 中登记的唯一代码起点：`lessons/lesson-04-loop-engineering`。
- 选择性继承 AgentLoop、ToolRegistry、ModelClient、SupportResponse parser 和 console；不复制 Session、Memory、RAG 或 Context 模块。

## 设计

- 新增模块：`app/workflow/refund.py`，定义状态枚举、合法转移、流程结果和确定性退款规则。
- 入口和用户流程：用户输入一笔订单编号及商品未使用状态；Workflow 先调用有界 Loop 调查订单，若模型直接返回 final 则由应用通过同一白名单注册表查询指定订单，再由状态机评估政策并展示决定和状态轨迹。
- 数据流：单笔退款输入 -> pending -> investigating -> AgentLoop/订单工具 -> evaluating -> approved/rejected -> CLI 结果。
- 为状态枚举增加仅供展示的中文阶段名称；状态转移日志、失败日志、最终轨迹同时输出中文说明和稳定的英文状态值，不改变内部状态机契约。
- 配置与依赖：标准库 Enum/dataclass，无新增依赖；fixture 本地化。

## 增量演进

从 Lesson 04 选择性延续独立快照。增加 Workflow 模块；入口只运行退款请求，由固定状态机编排 Loop 调查阶段和确定性规则。

## 风险与决定

- 动态 Loop 只能在 investigating 阶段收集事实，不决定退款；审批条件完全由代码执行。
- 本课不执行真实副作用，仅返回教学用决定，避免把示例政策误认为真实交易能力。

## 通用实时流程日志

- 工作流继承 ModelClient/ToolRegistry 通用日志；状态事件在实际转移处记录，不在结束后回放模型或工具详情。
- 测试验证工作流状态、模型请求及工具结果的先后顺序和真实数据，并覆盖 TTY/非 TTY、flush 与凭据约束。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 集成测试断言批准/拒绝轨迹和非法转移日志均包含中文说明与英文状态值。
- 启动脚本/运行检查：`bash -n run.sh`，并使用 mock 输入分别观察批准与拒绝轨迹。
- 如修改继承行为，需要执行的父课回归测试：Lesson 04 离线单测。

## 验证结果

- Lesson 14 全套离线测试：30 项通过。
- 修改的 Python 文件：`get_errors` 未发现错误；`git diff --check` 通过。