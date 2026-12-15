# 实施计划：lesson-10-workflow-state-machine

## 起点

- 前一课快照：`lessons/lesson-09-loop-engineering`。
- 必须保持的现有接口/模块：AgentLoop、ToolRegistry、SupportResponse parser、Session/Memory/Retriever/Context/ModelClient。

## 设计

- 新增模块：`app/workflow/refund.py`，定义状态枚举、合法转移、流程结果和确定性退款规则。
- 入口和用户流程：用户输入 `/refund <order_id> <yes|no>`；Workflow 先调用有界 Loop 调查订单，若模型直接返回 final 则由应用通过同一白名单注册表查询指定订单，再由状态机评估政策并展示决定和状态轨迹。
- 数据流：退款命令 -> pending -> AgentLoop/订单工具 -> investigating -> deterministic policy -> evaluating -> approved/rejected -> CLI/history。
- 配置与依赖：标准库 Enum/dataclass，无新增依赖；fixture 本地化。

## 增量演进

从 Lesson 09 复制独立快照。增加 Workflow 模块并扩展 CLI 命令；普通客服请求仍走 AgentLoop，退款请求则由固定状态机编排 Loop 调查阶段和确定性规则。

## 风险与决定

- 动态 Loop 只能在 investigating 阶段收集事实，不决定退款；审批条件完全由代码执行。
- 本课不执行真实副作用，仅返回教学用决定，避免把示例政策误认为真实交易能力。

## 通用实时流程日志

- 工作流继承 ModelClient/ToolRegistry 通用日志；状态事件在实际转移处记录，不在结束后回放模型或工具详情。
- 测试验证工作流状态、模型请求及工具结果的先后顺序和真实数据，并覆盖 TTY/非 TTY、flush 与凭据约束。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 启动脚本/运行检查：`bash -n run.sh`，并使用 mock 输入分别观察批准与拒绝轨迹。
- 如修改继承行为，需要执行的前序课程回归测试：Lesson 09 离线单测。