# Lesson 23：主 Agent 动态编排、Worker 派发与结果汇总

## 需求引子

Lesson 22 已能让订单与配送两个角色提出受限工具调用，并校验 handoff、来源和冲突；但它总是创建这两个固定子任务。只查订单状态也会走配送流程，其他目标则没有可选的 Worker 分工。本课是从 Lesson 22 分出的可选扩展，不是核心主线前置。

## 核心原理

```mermaid
flowchart TD
    request["用户任务"] --> contract["Lesson 22 TaskContractBuilder"]
    contract --> mode{"运行模式"}
    mode -->|"默认：LLM"| manager["主 Agent：TaskContract + WorkerCatalog"]
    mode -->|"--demo：离线"| preset["两个确定性示例计划"]
    manager --> planjson["严格 JSON task plan"]
    preset --> validate["TaskPlanParser：整图校验"]
    planjson --> validate
    validate --> graph["有界任务图：1–4 个登记 Worker"]
    graph --> loop["Coordinator 按拓扑顺序遍历"]
    loop --> ref{"依赖与引用可用?"}
    ref -->|"否"| skip["handoff 标记 skipped"]
    ref -->|"是"| worker["Worker 提议唯一授权工具"]
    worker --> check["协调器校验工具名和输入"]
    check --> tool["Lesson 22 ToolRegistry 执行本地工具"]
    tool --> handoff["工具结果生成子任务 handoff"]
    handoff --> loop
    skip --> loop
    loop --> merge["校验归属、合并 claims 与实际 sources"]
    merge --> result["completed / partial 结果"]
```

Manager 只能从代码登记的 Worker 目录中选择角色，最多生成 4 个任务。每个任务有稳定 ID、唯一 Worker、目标、输入和前序依赖；整个图在第一次工具执行前校验。订单 Worker 的订单号必须与父契约一致。配送 Worker 的 tracking number 必须引用某个显式依赖任务的 `order.tracking_number`，执行时再从成功 handoff 中读取真实值。

默认模式中，主 Agent 先生成任务图，Worker 再分别提出单工具调用；工具事实、来源和最终 claims 由本地协调器生成。`--demo` 使用同一 parser、coordinator 和工具注册表，但以确定性计划及本地工具展示轨迹，不调用模型。

## 模块与目录

- `app/agents/planner.py`：Worker 能力目录、严格 task-plan schema、依赖/输入来源验证和 LLM Manager。
- `app/agents/coordinator.py`：二次校验、串行依赖执行、handoff 引用解析、失败跳过及冲突安全合并。
- `app/agents/worker.py`：承接 Lesson 22 的角色化 LLM Worker 与单工具提案检查。
- `app/task/`、`app/context/`、`app/model/`、`app/tools/`：承接父课任务契约、上下文、模型协议、日志和本地工具。
- `main.py`：默认真实 LLM 流程、双场景离线 demo 和 CLI 错误处理。
- `tests/`：离线 mock 模型及工具结果，验证任务图差异、依赖传值、拒绝边界和聚合。

## 运行和测试

运行确定性场景，不需要 API Key：

```bash
cd lessons/lesson-23-dynamic-agent-orchestration
./run.sh --demo
```

使用真实模型时，在仓库根目录 `.local/.env` 配置兼容 Chat Completions 的服务。启动脚本会读取该文件；密钥不要提交。

在课程目录执行以下命令创建并编辑共享配置文件：

```bash
mkdir -p ../../.local
${EDITOR:-vi} ../../.local/.env
```

将以下变量逐行写入 `.local/.env`，并替换为自己的配置值：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
LLM_BASE_URL=https://api.example/v1
```

在课程目录运行默认模式并输入任务：

```bash
./run.sh
```

代表性输入：

```text
Task: Find shipping status for ORD-1001
```

运行离线单元测试：

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

首次运行 `run.sh` 会准备本课独立 `.venv/`；课程不依赖第三方包。若系统缺少 venv 支持，脚本会提示并回退到系统 Python。默认模式需要 `LLM_API_KEY`、`LLM_MODEL`；`LLM_BASE_URL` 可选，缺省为 OpenAI 兼容服务地址。

## 使用步骤与预期结果

1. 执行 `./run.sh --demo`。第一种目标是“查询订单状态”，计划只有 `order_lookup`，轨迹中只出现 `lookup_order`；第二种目标是“查询物流状态”，计划包含 `order_lookup` 和依赖它的 `shipment_lookup`。
2. 观察第二种场景：订单工具返回 `TRK-1001` 后，协调器将其解析为配送输入，再运行 `lookup_shipment`。结果应包含 `order.status`、`shipping.status`，来源为两个实际执行的工具；两种目标的计划长度和 Worker 轨迹不同。
3. 执行 `./run.sh` 并输入上面的物流请求。默认模式会先显示 Manager 上下文、完整模型请求/返回日志和结构化任务计划，再显示每个 Worker 的角色上下文、受限提案、工具结果和 handoff。模型回复可能变化，稳定验收点是 task plan 通过整图校验、物流号来自前序 handoff、工具来源与成功调用一致。
4. 在离线测试中，订单失败或 tracking claim 缺失时，配送 handoff 应为 `skipped`，且不应调用配送工具；未知 Worker、伪造输入和非法依赖应在任何工具执行前失败。

步骤 1 先隔离观察图结构和真实依赖传值，不要求配置模型；步骤 3 再将真实 LLM 生成计划的非确定性与确定性执行边界接起来。离线测试固定模型响应与工具数据，使安全拒绝和状态变化可重复验证。

## 课程中的承上启下

唯一代码父课是 Lesson 22。Lesson 23 承接其 `TaskContract`、`ModelClient`、`ContextBuilder`、角色 Worker、单工具限制、工具注册表、结构化 handoff 和安全合并；Lesson 16 的任务契约仅经由 Lesson 22 的数据契约延续，不构成第二个代码起点。

相同的“查询订单/物流”场景在 Lesson 22 中固定调用订单和配送两个 Worker；本课新增 Manager 任务规划、显式 Worker 能力目录、有界 task graph 和依赖引用，订单查询可只派发订单 Worker，物流查询才建立订单到配送的依赖。这个差异把主 Agent 的动态分工变成可观察的计划、调用轨迹和测试断言。

本课解决固定分工无法适配不同任务目标的问题，但目前按拓扑顺序串行执行，且只使用本地 Worker 与工具。并行调度、跨进程恢复和失败补偿仍未解决，可作为后续协作/长任务专项；Lesson 23 不增加多 Agent 的必修前置关系。

## 本课边界

- 最多 4 个任务；只支持代码明确登记的 Worker 和本地工具。
- 不并行调度，不动态创建 Worker，不运行分布式 Agent 服务。
- 不实现重试、checkpoint、队列或失败补偿框架。
- 不允许 Manager 或 Worker 直接执行工具；协调器是唯一的工具执行与 handoff 汇总边界。