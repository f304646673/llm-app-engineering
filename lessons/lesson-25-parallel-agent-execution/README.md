# Lesson 25：并行子任务执行与结果汇总

## 需求引子

Lesson 23 已让主 Agent 生成经过校验的任务 DAG，并由 Worker 以 handoff 返回可验证事实，但 Coordinator 按任务逐项执行。两个互不依赖的查询因此相互等待。本课是可选扩展，唯一代码父课为 Lesson 23。

## 核心原理

```mermaid
flowchart TD
    request["用户任务"] --> contract["Lesson 23 TaskContract"]
    contract --> manager["Manager 生成任务 DAG"]
    manager --> validate["TaskPlanParser 校验任务、Worker 和依赖"]
    validate --> ready["Coordinator 选取 ready tasks"]
    ready --> parallel["有界 ThreadPool 并发执行"]
    parallel --> barrier["依赖层 barrier：收集 handoff"]
    barrier --> depend{"还有依赖任务吗？"}
    depend -->|"有：解析成功 handoff"| ready
    depend -->|"无"| merge["按计划顺序校验并合并"]
    merge --> result["completed / partial + claims / sources"]
```

每个 ready batch 只含其依赖均已结束的任务。批次内任务并发，批次结束后才解析依赖引用并推进下层。Worker 仍使用 Lesson 23 的唯一授权工具和 handoff；执行完成的先后不会改变合并顺序。`--demo` 包含订单→物流依赖和订单查询+退货政策查询两个独立 Worker 场景。

## 模块与目录

- `app/agents/planner.py`：承接 Worker 白名单和完整 task-plan 校验，增加只读政策 Worker。
- `app/agents/coordinator.py`：将串行遍历替换为有界 ready-set 并发与 barrier，按计划顺序 fan-in。
- `app/tools/registry.py`：新增本地只读退货政策工具，作为并行分支的具体业务能力。
- `app/model/`、`app/console.py`、`app/task/`：承接父课模型协议、流程日志和任务契约。
- `main.py`：真实模型默认路径与确定性离线 `--demo`。
- `tests/`：屏障测试证明独立工具确实重叠执行，并验证依赖、失败隔离及稳定合并。

## 运行和测试

运行离线示例，无需 API Key：

```bash
cd lessons/lesson-25-parallel-agent-execution
./run.sh --demo
```

demo 会依次展示：单 Worker；订单 handoff 后才执行物流查询；订单与政策两个独立查询进入同一并行批次并汇总。关键稳定输出包括 `并行批次开始`、`并行批次汇合`、`Coordinator status: completed` 和两个实际工具来源。普通模型答复可能变化，但本地 demo 和测试确定。

运行离线测试：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

默认模式调用真实兼容 Chat Completions 服务。需要时在仓库根目录 `.local/.env` 配置：

```bash
mkdir -p ../../.local
```

```bash
${EDITOR:-vi} ../../.local/.env
```

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
LLM_BASE_URL=https://api.example/v1
```

```bash
./run.sh
```

示例任务：

```text
Find order status and return policy for ORD-1001
```

如果模型服务在 `LLM_TIMEOUT_SECONDS` 内没有返回，入口会输出 `Model request failed: Model API request timed out ...` 并以非零状态退出；这表示请求没有从配置的服务端及时返回，不是并行调度器失败。检查 `.local/.env` 中的服务地址、模型名及服务连通性。无需访问外部服务时运行 `./run.sh --demo`。

模型可能选择不同计划；验收重点是合法任务图经整图校验、无依赖任务进入同一并行批次、依赖任务等待 handoff，最后按计划顺序输出来源和 claims。模型请求体、完整返回体和工具调用沿用父课流程日志模块。

## 使用步骤与预期结果

1. 执行 `./run.sh --demo`。第一场只查询订单；它建立父课的动态任务图基线。
2. 观察物流场景：订单 Worker 成功产生 tracking claim 后，下一批才运行配送 Worker。这个 barrier 保证下游只看到真实完成的依赖。
3. 观察并行场景：`order_lookup` 与 `policy_lookup` 同属一个 ready batch；工具结果都返回后，协调器将 claims 和 sources 按计划顺序汇总。离线屏障测试让两个查询互相等待对方进入执行区，证明不是仅在日志上声称并行。
4. 运行默认模式并输入示例任务。Manager 可动态组合订单与政策 Worker；模型所选计划非确定，稳定验收点是依赖和 handoff 校验、并行层边界及稳定 fan-in。

步骤 1 先建立可重复的计划差异；步骤 2 检查依赖语义没有被并发破坏；步骤 3 再观察并行带来的行为差异和合并结果。

## 课程中的承上启下

唯一代码父课是 Lesson 23。它已提供 task contract、受限 Worker catalog、完整依赖图验证、handoff 和冲突安全聚合；同一场景在父课中按计划逐项执行。本课只改变调度策略，并增加一个独立只读政策查询，使两个不相关任务可以真实并行。

本课解决单进程内独立查询不必要串行的问题。它不解决分布式调度、并发写入、重试/取消、事务补偿或外部副作用冲突；这些限制为后续可靠性或生产调度专题留下边界。本课不是多 Agent 基础前置。

## 本课边界

- 最多四个任务；线程并发数不会超过任务上限。
- 同层 Worker 使用本地只读工具；不支持分布式 Worker 和并发写事务。
- 一个失败分支不会取消独立分支；依赖失败的下游任务标记 `skipped`。
- 不承诺以任务完成时间排序；输出顺序始终服从经过验证的计划。
