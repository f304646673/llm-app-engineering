# 实施计划：lesson-22-multi-agent-collaboration

## 起点

- 课程定位：扩展：协作。
- `LESSONS.md` 中登记的代码起点：Lesson 16。
- 唯一直接演化父课：Lesson 16。
- 选择理由：父课 TaskContract 已定义目标、约束、假设、成功条件和订单 ID；本课把该契约交给多个有明确职责的 worker。
- 必须保持：`TaskContractBuilder`、结构化订单工具、输出/配置契约。
- 选择性复制契约、配置、工具、上下文构造器、模型客户端和必要协议测试；不引入 Lesson 17/18/21 源码或通用规划器。

## 设计

- 选择性承接 Lesson 16 的 `Settings`、`ModelClient`、`ContextBuilder` 和通用请求/响应日志。
- 新增 `app/agents/worker.py`：每个角色构造独立上下文、请求单个角色限定的工具调用，并校验模型返回的工具名/参数。
- `app/agents/coordinator.py`：子任务、handoff 数据类、顺序委派、claim 冲突检查和确定性合并。
- 订单 worker 的模型请求只能使用 contract.order_id；配送 worker 只接收订单 handoff 中实际验证的 tracking number。
- `main.py` 默认从环境配置模型并运行两个 LLM worker；`--demo` 使用固定 worker 保持无密钥离线流程。
- 模型输出只决定角色任务中的单一工具调用；工具事实、handoff claims/sources 仍取自真实本地工具返回值。

## 增量演进

仅从 Lesson 16 选择性复制源码，不借用 Lesson 17/18 工具发现/MCP 实现，也不使用 Lesson 21 checkpoint。契约和 tools registry 是单一父课内的已有模块。并行调度不是当前教学目标；先以依赖顺序明确展示数据流与责任边界。

## 通用流程日志

每个 LLM worker 通过继承的 `ModelClient` 发送请求，由模型边界输出实际请求体、完整响应体和归一响应；协调器在实际委派、工具执行、handoff 验证和合并时输出流程事件。离线 demo 不伪造 LLM 请求日志。

## 风险与决定

- worker 是拥有独立角色上下文、每次只允许提出一个本地工具调用的受限 LLM Agent，不是开放式自主智能体。
- 所有 claim 使用命名空间，避免将订单状态和物流状态误认为同一字段；同一命名 claim 的冲突必须拒绝。
- worker 依赖按序执行，配送 worker 不会收到猜测的 tracking number。
- 模型输出非确定；工具 allowlist、参数与委派输入精确匹配、实际工具返回值共同构成验证边界。

## 验证计划

- 离线测试 mock 两个 LLM worker，覆盖受限工具调用、tracking handoff 顺序、缺失依赖跳过、来源合并和冲突拒绝。
- 运行全课 unittest、`./run.sh --demo`、默认模式缺配置测试、`bash -n run.sh`、`test -x run.sh`、`git diff --check` 和 Git 忽略规则检查。
