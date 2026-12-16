# 实施计划：lesson-22-multi-agent-collaboration

## 起点

- 课程定位：扩展：协作。
- `LESSONS.md` 中登记的代码起点：Lesson 16。
- 唯一直接演化父课：Lesson 16。
- 选择理由：父课 TaskContract 已定义目标、约束、假设、成功条件和订单 ID；本课把该契约交给多个有明确职责的 worker。
- 必须保持：`TaskContractBuilder`、结构化订单工具、输出/配置契约。
- 选择性复制契约、配置、工具和必要协议测试；不需要模型客户端和规划器，不引入 Lesson 17/18/21 源码。

## 设计

- 新增 `app/agents/coordinator.py`：子任务、handoff 数据类、订单/配送专责 worker、顺序委派、claim 冲突检查和确定性合并。
- 订单 worker 查询 contract.order_id；配送 worker 只消费订单结果中的真实 tracking number。
- `main.py` 通过 TaskContractBuilder 澄清/构造任务契约，调用 Coordinator 并显示结构化 handoff 与合并结果。
- 演示和测试都使用 Lesson 16 的本地只读 ToolRegistry，无网络和外部模型。

## 增量演进

仅从 Lesson 16 选择性复制源码，不借用 Lesson 17/18 工具发现/MCP 实现，也不使用 Lesson 21 checkpoint。契约和 tools registry 是单一父课内的已有模块。并行调度不是当前教学目标；先以依赖顺序明确展示数据流与责任边界。

## 通用流程日志

本课不发起模型请求，因此不构造模型请求/响应日志；工具执行沿用父课工具协议。委派、handoff、合并事件通过父课 `print_process` 输出真实发生的协调事件，不回放或冒充模型日志。

## 风险与决定

- 示例 worker 是受限的本地专责函数，不是开放式自主智能体。
- 所有 claim 使用命名空间，避免将订单状态和物流状态误认为同一字段；同一命名 claim 的冲突必须拒绝。
- worker 依赖按序执行，配送 worker 不会收到猜测的 tracking number。

## 验证计划

- 离线测试成功委派/来源合并、tracking number 缺失跳过和 claim 冲突拒绝。
- 运行全课 unittest、CLI 演示、`bash -n run.sh`、`test -x run.sh`、`git diff --check` 和 Git 忽略规则检查。
