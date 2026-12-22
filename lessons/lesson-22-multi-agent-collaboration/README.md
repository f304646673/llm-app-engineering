# Lesson 22：多 Agent 分工、委派与结果合并

## 需求引子

Lesson 16 通过 `TaskContract` 明确目标、限制和成功条件，但由一个执行者处理完整任务。订单和配送可分配给不同专责 worker；然而交接如果没有共同任务 ID、结构化 claims 和来源，协调器就无法安全整合结果。

## 核心原理

```mermaid
flowchart TD
    request["用户请求"] --> contract["Lesson 16 TaskContractBuilder"]
    contract --> decompose["Coordinator 创建有序子任务"]
    decompose --> orderctx["订单 Agent 专属上下文"]
    orderctx --> orderllm["LLM 提出 lookup_order 调用"]
    orderllm --> ordercheck["协调器校验授权工具和订单 ID"]
    ordercheck --> order["执行本地 lookup_order"]
    order --> handoff1["工具结果生成 order handoff"]
    handoff1 --> tracking{"存在真实 tracking number?"}
    tracking -->|"是"| shipctx["配送 Agent 专属上下文"]
    shipctx --> shipllm["LLM 提出 lookup_shipment 调用"]
    shipllm --> shipcheck["协调器校验工具及 handoff 中的运单号"]
    shipcheck --> shipping["执行本地 lookup_shipment"]
    tracking -->|"否"| skip["配送 handoff 标记 skipped"]
    shipping --> handoff2["校验 shipping handoff"]
    handoff2 --> merge["命名空间隔离 claims 并合并来源"]
    skip --> merge
    merge --> conflict{"同名 claim 值冲突?"}
    conflict -->|"是"| reject["AgentMergeConflict"]
    conflict -->|"否"| result["completed / partial 结构化结果"]
```

两个 worker 是角色不同、每次只请求一个本地工具的 LLM Agent。模型只能提出调用；协调器校验工具名和参数，工具返回值才是 handoff claims/sources 的事实来源。订单 handoff 中实际取得的 tracking number 是配送 worker 的唯一输入；合并使用 `order.*` 和 `shipping.*` 命名空间，相同 claim 键若出现不同值则失败，不以覆盖掩盖冲突。

## 模块边界

- `app/task/contract.py`：从唯一代码父课 Lesson 16 承接任务契约。
- `app/agents/worker.py`：从 Lesson 16 的模型边界选择性承接 `ModelClient`/`ContextBuilder`，为两个角色构造独立上下文并验证单工具调用。
- `app/agents/coordinator.py`：定义子任务和 handoff、执行顺序委派、校验模型提案、验证交接并安全合并。
- `app/model/`、`app/context/`、`app/config.py`：选择性承接 Lesson 16 的模型、上下文和配置模块。
- `app/tools/registry.py`：父课本地只读工具；本课不引入工具发现或 MCP。
- `main.py`：默认调用两个专责 LLM Agent；`--demo` 用确定性 worker 展示同一委派和合并流程。

## 运行和测试

配置共享模型参数后，默认命令会实际请求 LLM 两次：一次用于订单专责 Agent，一次用于配送专责 Agent。`run.sh` 会读取仓库根目录 `.local/.env`。

```bash
cd lessons/lesson-22-multi-agent-collaboration
mkdir -p ../../.local
${EDITOR:-vi} ../../.local/.env
```

`.local/.env` 中填写模型配置，使用自己的值，不要提交该文件：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

运行一个物流查询任务：

```bash
printf 'Find shipping status for ORD-1001\n' | ./run.sh
```

无凭据运行同样的确定性协调流程：

```bash
./run.sh --demo
```

离线测试：

```bash
cd lessons/lesson-22-multi-agent-collaboration
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互与预期结果

真实运行会先打印包含 `ORD-1001` 的任务契约，然后依次显示订单 Agent 和配送 Agent 的不同 system context、实际 LLM 请求/响应、协调器验证过的工具调用、工具事实和结构化 handoff。模型回复非确定，交互大致如下，字段顺序或措辞可能不同：

```text
Task contract: ... "order_id": "ORD-1001" ...
[LLM请求体] ... role=system ... order specialist Agent ...
[LLM响应] ... {"type":"tool_call","name":"lookup_order","arguments":{"order_id":"ORD-1001"}}
[流程] worker=order_specialist tool=lookup_order result=..."tracking_number":"TRK-1001"...
"worker": "order_specialist"
"sources": ["lookup_order"]
[LLM请求体] ... role=system ... shipping specialist Agent ...
[LLM响应] ... {"type":"tool_call","name":"lookup_shipment","arguments":{"tracking_number":"TRK-1001"}}
[流程] worker=shipping_specialist tool=lookup_shipment result=..."status":"in_transit"...
"worker": "shipping_specialist"
Coordinator status: completed
Merged claims: {"order.status": "shipped", "order.tracking_number": "TRK-1001", "shipping.status": "in_transit", ...}
Sources: lookup_order, lookup_shipment
```

稳定验收点是两次角色提示不同、第二次模型上下文包含第一项工具实际返回的 `TRK-1001`、每个 worker 只能提议对应工具且参数必须与委派输入一致、最终来源来自真实工具执行。模型输出非确定；演示模式和 mock 测试用于无密钥复现。若订单结果没有 tracking number，配送 worker 标记 `skipped`，不会产生第二次模型调用或工具调用；同名 claim 冲突时协调器报错，不生成成功合并。

## 课程演进

唯一代码起点仍为 Lesson 16。父课由一个 Agent 基于任务契约与工具结果执行任务；本课选择性承接其 TaskContract、ModelClient、ContextBuilder、配置和工具协议，新增角色化模型上下文、顺序委派、受限调用验证、结构化 handoff、来源合并和冲突拒绝。这里的 LLM 决定每个专责 worker 要提出的单一工具调用；协调器决定委派次序、验证真实参数来源并安全合并。Lesson 17/18 的工具接口与 Lesson 21 的 checkpoint 只作可选概念参考，不构成其他代码起点。当前仍是固定的两个角色和本地工具，不处理通用子任务规划、并行或跨进程协作；这些能力属于未来可选的协作扩展方向。

## 非目标

不动态创建 Agent、不并行调用 worker、不通过多数投票消解冲突，也不替代 Lesson 16 的任务契约和本地工具校验。
