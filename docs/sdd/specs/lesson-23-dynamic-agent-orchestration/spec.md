# 功能规格：lesson-23-dynamic-agent-orchestration

状态：已验证

## 问题

Lesson 22 已展示多 Agent 的受限工具调用、结构化 handoff 和安全合并，但协调器始终把任务拆成固定的订单与配送两步，并硬编码执行顺序。它无法根据不同用户目标选择只派发一个 worker，或在需要时建立依赖任务。

## 用户场景

作为主 Agent，我需要根据任务契约动态拆分有限子任务、从已登记的 Worker 能力中分派执行者、按数据依赖传递结果并汇总 handoff，以便相同系统能完成只查订单和查订单加配送状态两类不同任务。

## 目标

- 由主 Agent 根据 `TaskContract` 和 Worker 能力目录生成受限的结构化任务计划。
- 允许计划动态包含一个或多个 Worker 子任务，以及显式任务 ID 和前置依赖。
- 在执行前确定性校验计划：任务数量上限、ID 唯一、Worker 已登记、依赖已声明且按拓扑顺序出现、输入契约合法。
- 按有效计划顺序分派 Worker；将先前成功 handoff 中的真实 claim 值解析为后续任务输入。
- 保留 Lesson 22 的 worker 单工具调用、结构化 handoff、来源收集和冲突安全合并能力。
- 展示不同任务目标会产生不同任务图和 Worker 轨迹。

## 非目标

- 不并行调度、不动态创建或改写 Worker、不运行分布式 Agent 服务。
- 不允许模型生成或调用目录外 Worker/工具，不实现任意 Python 代码或工具执行。
- 不引入复杂任务队列、checkpoint、重试/补偿框架或多轮自主管理循环。
- 不改变 Lesson 22 固定协作案例，也不将本课设为核心必修。

## 功能要求

- **FR-1：** Worker 目录由应用代码显式登记，每个条目包含稳定名称、能力描述及唯一授权工具。
- **FR-2：** 主 Agent 以任务契约和轻量 Worker 目录为输入，返回严格 JSON task plan；每个任务包含 `id`、`worker`、`objective`、`input_data`、`depends_on`。
- **FR-3：** 任务计划必须满足严格 schema、最多 4 个任务、唯一合法 ID、唯一登记 Worker、唯一依赖、依赖只能引用计划中更早的任务且不得自依赖。
- **FR-4：** 输入参数可使用结构化引用 `{"$from_task":{"task_id":"order_lookup","claim":"order.tracking_number"}}`；引用必须指向显式依赖的已完成任务和存在的 claim，解析后才传给 Worker。
- **FR-5：** `order_specialist` 只能处理精确等于父任务契约订单号的 `lookup_order` 输入；`shipping_specialist` 只能处理 `lookup_shipment` 的 tracking number；Worker 只能提议目录登记的授权工具且参数必须等于分派输入。
- **FR-6：** Worker 结果仅由成功工具观察构造 handoff；依赖任务遇到失败或所需 claim 缺失时标记为 skipped，不执行其工具。
- **FR-7：** 聚合器校验每个 handoff 属于当前计划/Worker，拒绝同名 claim 冲突，并按实际成功工具生成合并来源。
- **FR-8：** 对只需订单状态的任务，主 Agent 可生成一个订单子任务；对需要配送状态的任务，可生成订单查询及依赖 tracking number 的配送子任务。
- **FR-9：** LLM task planner 与 Worker 使用继承的 `ModelClient` 和完整实时日志；离线测试 mock 模型与工具。

## 验收标准

- **AC-1：** 给定“查询 ORD-1001 订单状态”，mock planner 返回一个订单子任务；只调用订单 Worker 和 `lookup_order`，结果含 `order.status`，不调用配送 Worker。
- **AC-2：** 给定“查询 ORD-1001 物流状态”，mock planner 返回两个依赖子任务；第二个 Worker 收到的 tracking number 必须来自第一个工具实际结果；结果合并含两类 claims 和真实来源。
- **AC-3：** 未登记 Worker、重复任务 ID、未知/未完成依赖、计划超上限、无效字段或非法 JSON 在任何工具执行前失败。
- **AC-4：** order worker 尝试使用与契约订单号不同的输入、worker 请求未授权工具或修改输入参数时不执行该工具。
- **AC-5：** 前置 Worker 失败或未产生后续任务所需 claim 时，后续任务 skipped；其他可独立执行且不依赖失败项的任务按有效计划执行。
- **AC-6：** 冲突 handoff 不产生成功合并；final sources 与成功工具执行集合一致。
- **AC-LOG：** 离线测试验证主 Agent 计划请求、Worker 请求、工具调用/结果按实际顺序可见，完整请求/响应 body 与凭据遮蔽沿用父课实现，非 TTY 无 ANSI。
- **AC-7：** `./run.sh --demo` 确定性展示订单单 Worker 与订单+配送两个不同任务计划；真实入口无配置时于模型请求前退出。

## 约束

- 使用 Python 标准库；课程虚拟环境与前台 `run.sh` 独立。
- 定位为可选扩展 Lesson 23，唯一直接演化父课为 Lesson 22。
- 选择性承接 Lesson 22 的 `TaskContract`、`Settings`、`ModelClient`、`ContextBuilder`、流程日志、工具协议/注册表和受限 `LLMWorker` 接口；动态 task plan 和调度器为本课新增。
- Lesson 16 的任务契约与 Lesson 17/18 的 Worker/工具概念仅按接口边界参考，不复制源码，不构成额外父课。
- 凭据只从根 `.local/.env` 或环境变量读取；离线测试不需要真实 Key。

## 失败场景

- task planner 返回非法 JSON、超限任务、未知 Worker 或无效依赖：整个计划在执行前拒绝。
- 订单 ID 与 TaskContract 不一致：订单 Worker 不执行。
- 上游 Worker 失败或没有提供被引用 claim：依赖 Worker skipped，不伪造输入。
- worker 调用错误、工具异常或 handoff 冲突：不生成成功聚合结果。

## 依赖与待确认问题

- 无第三方依赖；复用 Lesson 22 的本地 `lookup_order`、`lookup_shipment` 工具。
- 调度先按模型计划中已校验的拓扑顺序串行执行；并行执行与失败重试不属于本课范围。

## 验证方式

- 在本课 `.venv/` 中运行 `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 用 mock planner/worker 验证不同目标产生不同的子任务集合、任务引用取自真实 handoff、非法计划不触发工具。
- 运行 `./run.sh --demo`、`bash -n run.sh`、`test -x run.sh`、`git check-ignore .local/.env .venv/`、`git diff --check`。
- 默认 LLM 入口缺配置测试确认退出码 2 且不发送网络请求；不触发真实 API。
