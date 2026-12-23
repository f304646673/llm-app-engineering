# 实施计划：lesson-25-parallel-agent-execution

## 起点

- 课程定位（主线/扩展）：扩展：并行协作。
- `LESSONS.md` 中登记的代码起点：Lesson 23 动态 Agent 编排。
- 唯一直接演化父课：Lesson 23。
- 选择该起点的理由：它已有经校验的任务 DAG、受限 Worker、handoff 和合并；唯一缺口是当前逐项串行调度。
- 必须保持的接口/模块及其来源：TaskPlan/PlannedTask、TaskPlanParser、WorkerCatalog、AgentHandoff、ToolRegistry、TaskContract、`app/console.py`。
- 选择性复制/不引入的模块：复制 Lesson 23 完成本流程所需的配置、模型、上下文、任务、agent 与 tool 模块；不加入 Skills、checkpoint、memory、分布式队列。

## 设计

- 新增模块：有界依赖层并发调度；独立只读退货政策查询工具/Worker。
- 入口和用户流程：构造目标契约→Planner 生成 task DAG→校验→并发执行 ready tasks→收集 handoffs→按计划顺序合并→输出答案。
- 数据流：Worker 仍返回父课 AgentHandoff 契约；完成结果先按 task_id 暂存，批次 barrier 后解析依赖引用。
- 配置与依赖：标准库 `ThreadPoolExecutor`；最大 worker 数不超过任务数上限 4；无新增运行时依赖。

## 增量演进

仅从 Lesson 23 选择性复制 app 模块，保留其模型日志和工具执行边界。把串行 `for` 循环替换为显式 ready-set 批次执行；不改 task plan schema 或 handoff schema。新增 policy Worker/只读工具使并行区别在 demo 中可观察。Lesson 22/21 仅为路线背景，不复制源码，不作为运行时依赖。

## 通用流程日志

- 沿用 Lesson 23 的 `app/console.py`、ModelClient 和 ToolRegistry 日志边界。
- 为跨线程流程事件继续输出单条 flush 事件；不得并发拼接多行或在结尾重放轨迹。
- 请求体/返回体继续完整记录并按父课脱敏；测试 TTY/非 TTY、颜色、flush 和事件顺序。

## 风险与决定

- Worker 使用本地只读工具，避免本课偷偷引入并发写冲突。
- `urllib` 的读取超时可能直接抛出 `TimeoutError` 而非 `URLError`；在本课 ModelClient 边界统一转换成 `ModelAPIError`，让现有入口错误处理生效。
- 一个 ready 批次全部结束后再更新依赖状态，避免下游读取未完成 handoff。
- 执行完成时间不决定结果顺序；计划顺序是唯一稳定排序依据。

## 验证计划

- 针对性测试命令：`.venv/bin/python -m unittest discover -s tests -v`。
- 启动脚本/运行检查：`bash -n run.sh`、`./run.sh --demo`、检查可执行权限和非零退出传播。
- 父课回归：`lessons/lesson-23-dynamic-agent-orchestration/.venv/bin/python -m unittest discover -s lessons/lesson-23-dynamic-agent-orchestration/tests -v`。
