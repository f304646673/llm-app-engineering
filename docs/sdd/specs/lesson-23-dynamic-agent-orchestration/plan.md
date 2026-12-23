# 实施计划：lesson-23-dynamic-agent-orchestration

## 起点

- 课程定位：可选扩展课 Lesson 23。
- `LESSONS.md` 中登记的代码起点：Lesson 22。
- 唯一直接演化父课：Lesson 22 多 Agent 分工、委派与结果合并。
- 选择理由：Lesson 22 已有 TaskContract、Worker 调用边界、handoff schema、工具注册与安全合并；当前缺口明确是静态 decomposition 和硬编码派发顺序。
- 必须保持的接口/模块：`TaskContractBuilder`/`TaskContract`、`ModelClient.complete(messages)`、`ContextBuilder`、`app/console.py`、`ToolRegistry`、`WorkerToolCaller`/`LLMWorker` 的授权工具输入输出契约。
- 选择性复制：`app/config.py`、`console.py`、`context/`、`model/`、`task/`、`tools/`、`agents/worker.py`；重写本课 coordinator，不复制 Lesson 22 的静态 `AgentCoordinator.decompose()` 和 `_run_order/_run_shipping`。
- 省略：父课 deterministic fixed coordinator 作为运行代码；Lesson 17/18 Worker/Tool discovery 源码、Lesson 21 checkpoint 源码均不复制。

## 设计

- 新增 `app/agents/planner.py`：以 TaskContract 和 Worker 描述生成有界的 JSON subtask graph；严格解析 schema、限制任务数、ID、Worker 和依赖。
- 新增/扩展 `app/agents/coordinator.py`：校验订单输入契约，按任务顺序解析前置 handoff 引用，调用对应 Worker，生成 handoff，跳过依赖缺失任务，安全聚合 claims/sources。
- 新增 `app/agents/workers.py` 或在 coordinator 定义 `WorkerSpec`/`WorkerCatalog`：将 Worker 名、能力描述和授权工具显式关联，管理者只能选择已登记 Worker。
- 保留父课 `LLMWorker` 角色专属上下文与单工具约束；本课由 coordinator 根据 WorkerSpec 注入被授权工具。
- `main.py` 提供 `--demo` 确定性 scenario：一个目标动态生成订单单任务，另一个目标生成订单→配送依赖图；默认模式分别请求 Manager planner 和 Worker LLM。
- 新增离线 mock 测试覆盖动态 plan、任务数据引用、跳过、拒绝与汇总；复制父课通用 contract/worker/tool/model 测试并剔除固定 CLI 期望。
- 使用 Python 标准库、父课 requirements 与独立 run.sh。

## 增量演进

Lesson 22 是唯一源码父课。保留其任务契约、ModelClient、ContextBuilder、console 日志、ToolRegistry、ToolProtocol 和受限 LLMWorker；不保留固定两任务 coordinator 作为本课实现，因为其硬编码控制流正是本课要演进的对象。Lesson 16 只通过父课已经采用的 TaskContract 数据契约延续，不复制 Lesson 16；Lesson 17/18 只帮助区分 Worker 目录与工具目录，不复制其代码。

Task plan 使用精确 schema：`{"type":"task_plan","goal":"...","tasks":[{"id":"...","worker":"...","objective":"...","input_data":{},"depends_on":[]}]}`。引用只支持值对象 `{"$from_task":{"task_id":"...","claim":"..."}}`。Plan validator 在执行前校验所有任务和拓扑依赖；worker registry 将 order/shipping worker 映射到唯一的 lookup_order/lookup_shipment 工具。对订单 Worker 的输入必须与 contract.order_id 一致。Worker handoff 的 claims 使用 worker/task namespace，聚合器拒绝冲突并生成实际来源集合。

新流程先请求一次 Manager plan，然后按拓扑顺序对每个有效子任务请求 Worker 工具提案并本地执行，最后进行确定性合并。只做串行调度，不引入并发/重试/checkpoint。

## 通用流程日志

- 复用父课 `app/console.py`、ModelClient 请求/响应 body 日志与 ToolRegistry 工具调用日志。
- planner 与 worker 都通过父课 ModelClient；ModelClient 展示实际发出的 messages 和完整响应 body。自定义 plan 协议解析错误通过 `[流程]` 说明；不回放历史轨迹。
- 工具仅由已注册 ToolRegistry 执行，Worker 只能提案自己的映射工具，最终数据和 sources 仅由工具结果生成。
- 无新日志颜色/机制，不修改父课通用日志模块。

## 风险与决定

- 模型可能给出不完整/有环任务图：限制任务数、要求依赖指向已出现节点，并在执行前验证整图。
- 模型可能分配未知角色或篡改订单 ID：静态 WorkerCatalog 白名单和契约输入验证阻止工具调用。
- 为保证教学清晰，本课不并行，动态是任务图和 Worker 分派变化，不等于调度并发。
- 每个 worker 仍是 LLM 受限调用者；Manager 不直接执行工具，Coordinator 管理依赖和 handoff。

## 验证计划

- 针对性测试：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 用 manager mock 返回 order-only 和 order+shipping 两种计划；确认执行轨迹不同且依赖参数来自真实工具返回。
- 用非法计划及非法 Worker 调用断言 `ToolRegistry.execute` 未执行。
- 检查 `./run.sh --demo` 两个目标轨迹、默认缺配置退出、`bash -n run.sh`、权限、ignore、`git diff --check`。
- 运行父课 Lesson 22 全套测试以确认父课行为未被修改。
