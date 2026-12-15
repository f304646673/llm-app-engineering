# Lesson 10: Workflow and state machine

## 需求引子

Lesson 09 的 Loop 可以动态选择下一工具，但退款等固定业务必须遵守明确阶段和规则，不能让模型自由跳步或决定批准结果。

## 核心原理

```mermaid
flowchart TD
    command["用户输入 /refund、订单号和商品使用情况"] --> validate["主程序校验命令格式和当前 Session"]
    validate --> pending["状态机进入 pending"]
    pending --> investigating["状态机进入 investigating"]
    investigating --> loop["有界 AgentLoop 请求模型查询订单"]
    loop --> tool["应用用白名单工具读取订单事实；模型未请求时回退查询指定订单"]
    tool --> evaluating["状态机进入 evaluating"]
    evaluating --> policy{"代码检查送达状态、日期和商品使用情况"}
    policy -- "全部符合" --> approved["状态机进入 approved"]
    policy -- "条件不符或订单不存在" --> rejected["状态机进入 rejected 并记录原因"]
    approved --> display["主程序显示状态轨迹、决定和原因"]
    rejected --> display
    display --> memory["短期 Memory 保存决定摘要"]
```

调查阶段复用 Lesson 09 的有界 AgentLoop 和白名单 `lookup_order` 工具；如果模型未按协议请求工具，应用会直接查询指定订单，避免把模型摘要当成事实。是否批准由代码决定：订单已送达、商品未使用且送达不超过 30 天。找不到订单、尚未送达、商品已使用或日期超限都会拒绝并说明原因。流程只返回教学用决定，不执行真实退款。

## 模块与目录

- `app/workflow/refund.py`：退款状态机、合法转移、订单事实门槛和确定性政策。
- `app/loop/engine.py`、`app/tools/`：沿用 Lesson 09 的有界循环和订单工具。
- `app/output/`、`app/session/`、`app/memory/`、`app/retrieval/`：保留前课输出契约、会话、记忆与检索能力。
- `main.py`：新增 `/refund` 命令，显示状态轨迹并把决定摘要写入当前 Session。

## 运行和测试

```bash
cd lessons/lesson-10-workflow-state-machine
python -m venv .venv
./run.sh
```

运行对话需配置仓库根目录 `.local/.env` 中的模型参数；将示例占位符替换为自己的值，每项单独一行。离线测试：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 课程中的承上启下

本课继承 Lesson 09 的有界 Loop、Lesson 08 的工具白名单和前课 Session/Memory/结构化输出能力；它解决固定业务流程必须明确阶段、合法转移和确定性分支的问题。退款调查中模型只查询订单事实，代码再按政策评估，状态轨迹使批准或拒绝路径可直接观察。

Lesson 09 的 Loop 面向动态探索，无法表达退款等固定流程的强制顺序；本课由 Workflow 管控 investigating/evaluating 和终态。固定状态转移适合已知流程，但不能穷举目标明确、路径未知的开放任务；Lesson 11 将引入可检查计划，并让 Agent 根据工具观察重规划。订单资料是本地 fixture。

## 使用步骤与预期结果

1. 在仓库根目录 `.local/.env` 配置 `LLM_API_KEY` 和 `LLM_MODEL`，然后启动：

    ```bash
    cd lessons/lesson-10-workflow-state-machine
    python -m venv .venv
    ./run.sh
    ```

2. 输入用户 ID，运行一个符合规则的申请：

    ```text
    User ID: customer-001
    [<session-id>] > /refund ORD-1002 yes
    [流程] 退款状态转移 pending -> investigating
    [流程] 工具调用开始 name=lookup_order arguments={"order_id": "ORD-1002"}
    [流程] 工具执行完成 name=lookup_order result={"status": "delivered", ...}
    [流程] 退款状态转移 investigating -> evaluating
    [流程] 退款状态转移 evaluating -> approved
    Refund decision: APPROVED
    Reason: The unused item was delivered within the 30-day refund window.
    Investigation model steps: 2
    [<session-id>] > /refund ORD-1001 yes
    [流程] 退款状态转移 pending -> investigating
    [流程] 工具调用开始 name=lookup_order arguments={"order_id": "ORD-1001"}
    [流程] 工具执行完成 name=lookup_order result={"status": "shipped", ...}
    [流程] 退款状态转移 investigating -> evaluating
    [流程] 退款状态转移 evaluating -> rejected
    Refund decision: REJECTED
    Reason: The order has not been delivered.
    [<session-id>] > /quit
    ```

退款调查仍需要模型查询订单并完成结构化 final；模型措辞不参与政策判断。稳定的预期是流程只能按合法状态转移，`ORD-1002` 在示例日期可批准，`ORD-1001` 因未送达而拒绝，结果摘要会进入当前 Session 后续请求。离线测试不需要 API Key：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 流程日志

退款状态机在实际状态变更处输出转移事件；模型请求和 ToolRegistry 调用/结果也按执行顺序实时显示，工作流结束后不重复回放详细轨迹。TTY 使用紫色 `[流程]` 并逐条刷新，重定向时无 ANSI；API Key 会遮盖。

## 本课边界

本课不执行真实退款、不连接支付系统、不持久化可恢复工作流状态，也不把政策判断交给模型。30 天规则和订单 fixture 仅作教学示例；调查调用仍受 AgentLoop 上限约束。