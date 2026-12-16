# Lesson 22：多 Agent 分工、委派与结果合并

## 需求引子

Lesson 16 通过 `TaskContract` 明确目标、限制和成功条件，但由一个执行者处理完整任务。订单和配送可分配给不同专责 worker；然而交接如果没有共同任务 ID、结构化 claims 和来源，协调器就无法安全整合结果。

## 核心原理

```mermaid
flowchart TD
    request["用户请求"] --> contract["Lesson 16 TaskContractBuilder"]
    contract --> decompose["Coordinator 创建有序子任务"]
    decompose --> order["订单专责调用 lookup_order"]
    order --> handoff1["校验 order handoff 与来源"]
    handoff1 --> tracking{"存在真实 tracking number?"}
    tracking -->|"是"| shipping["配送专责调用 lookup_shipment"]
    tracking -->|"否"| skip["配送 handoff 标记 skipped"]
    shipping --> handoff2["校验 shipping handoff"]
    handoff2 --> merge["命名空间隔离 claims 并合并来源"]
    skip --> merge
    merge --> conflict{"同名 claim 值冲突?"}
    conflict -->|"是"| reject["AgentMergeConflict"]
    conflict -->|"否"| result["completed / partial 结构化结果"]
```

worker 是具有固定职责的本地函数，不是开放式自主模型。订单 handoff 中实际取得的 tracking number 是配送 worker 的唯一输入来源；合并使用 `order.*` 和 `shipping.*` 命名空间，相同 claim 键若出现不同值则失败，不以覆盖掩盖冲突。

## 模块边界

- `app/task/contract.py`：从唯一代码父课 Lesson 16 承接任务契约。
- `app/agents/coordinator.py`：定义子任务和 handoff、执行顺序委派、验证交接并安全合并。
- `app/tools/registry.py`：父课本地只读工具；本课不引入工具发现或 MCP。
- `main.py`：先构造契约，再展示 worker handoff、claims、sources 和最终状态。

## 运行和测试

完整确定性流程，无需 API Key：

```bash
cd lessons/lesson-22-multi-agent-collaboration
./run.sh --demo
```

用自定义请求运行同一协调器：

```bash
cd lessons/lesson-22-multi-agent-collaboration
./run.sh
```

输入示例：

```text
Task: Find shipping status for ORD-1001
```

离线测试：

```bash
cd lessons/lesson-22-multi-agent-collaboration
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互与预期结果

演示输出会先打印包含 `ORD-1001` 的任务契约，随后展示 `order_specialist` 的 `lookup_order` handoff，再展示消费 `TRK-1001` 的 `shipping_specialist` handoff，最后输出：

```text
Coordinator status: completed
Merged claims: {"order.status": "shipped", "shipping.status": "in_transit", ...}
Sources: lookup_order, lookup_shipment
```

配送 worker 的 `input_data` 应为 `{"tracking_number": "TRK-1001"}`。如果订单 handoff 没有 tracking number，配送 worker 显示 `skipped`、不调用工具，结果变为 partial；对同名 claim 注入矛盾值时，协调器明确报错，不产生合并成功结果。步骤按依赖顺序执行，使交接来源与冲突责任可检查；没有模型调用，所以输出稳定且离线可复现。

## 课程演进

唯一代码起点是 Lesson 16。父课输入的同一物流任务由一个有界 Agent 完成；本课保留其 TaskContract 和本地工具数据契约，新增有角色边界的两个专责 worker、结构化 handoff、来源合并和冲突拒绝。Lesson 17/18 的工具接口与 Lesson 21 的 checkpoint 只作可选概念参考，不构成其他代码起点。当前实现仍为顺序执行的本地专责函数，不处理通用子任务规划、并行或跨进程协作；这些能力属于未来可选的协作扩展方向。

## 非目标

不运行在线模型、不动态创建 Agent、不并行调用 worker、不通过多数投票消解冲突，也不替代 Lesson 16 的任务契约和本地工具校验。
