# Lesson 14：Workflow 与状态机

## 需求引子

Lesson 04 的有界 Loop 允许模型动态选择下一工具，适用于信息探索；退款等固定业务必须遵守明确阶段和规则，不能让模型自由跳步或决定批准结果。

## 核心原理

```mermaid
flowchart TD
    input["输入订单号和商品未使用状态"] --> pending["待处理 pending"]
    pending --> investigating["调查订单 investigating"]
    investigating --> loop["Lesson 04 AgentLoop 调查订单"]
    loop --> order["白名单工具返回订单事实"]
    order --> evaluating["按退款规则审核 evaluating"]
    evaluating --> policy{"代码检查送达状态、日期和使用状态"}
    policy -- "全部符合" --> approved["已批准 approved"]
    policy -- "条件不符" --> rejected["已拒绝 rejected 并记录原因"]
    approved --> output["显示状态轨迹和决定"]
    rejected --> output
```

调查阶段复用 Lesson 04 的有界 AgentLoop 和白名单 `lookup_order` 工具；如果模型未按协议请求工具，应用会查询指定订单，避免把模型摘要当成事实。是否批准由代码决定：订单已送达、商品未使用且送达不超过 30 天。流程只返回教学用决定，不执行真实退款。

## 模块边界

- `app/loop/`、`app/tools/`、`app/model/`、`app/output/`、`app/console.py`：选择性延续 Lesson 04 的有界循环、工具、模型、结构化响应和实时日志。
- `app/workflow/refund.py`：新增状态机、合法转移、订单事实门槛和确定性政策。
- `main.py`：接收一笔订单调查并显示状态轨迹、决定和原因；不管理 Session 或跨请求状态。

## 配置与运行

真实模型调用需要在仓库根目录 `.local/.env` 配置以下变量，每项单独一行：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

启动程序：

```bash
cd lessons/lesson-14-workflow-state-machine
./run.sh
```

输入一笔申请：

```text
Order ID: ORD-1002
Was the item unused? [yes/no]: yes
```

离线测试不需要 API Key：

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互

以下轨迹展示可能的批准路径；订单 fixture 和实际日期会影响最终分支，模型措辞不参与政策判断。离线测试固定日期，稳定验证批准、拒绝及非法转移。

```text
Order ID: ORD-1002
Was the item unused? [yes/no]: yes
[流程] 退款状态转移 pending（待处理） -> investigating（调查订单）
[流程] 工具调用开始 name=lookup_order arguments={"order_id": "ORD-1002"}
[流程] 工具执行完成 name=lookup_order result={"status": "delivered", ...}
[流程] 退款状态转移 investigating（调查订单） -> evaluating（按退款规则审核）
[流程] 退款状态转移 evaluating（按退款规则审核） -> approved（已批准）
Refund decision: APPROVED
Reason: The unused item was delivered within the 30-day refund window.
State path: pending（待处理） -> investigating（调查订单） -> evaluating（按退款规则审核） -> approved（已批准）
Investigation model steps: 2
```

模型请求前的真实上下文以青色 `[LLM上下文]` 逐条输出，ModelClient 归一响应以绿色 `[LLM响应]` 输出；退款状态和工具事件使用洋红色 `[流程]`。所有日志按执行顺序实时输出并逐条刷新；重定向时保留标签但无 ANSI 控制码。状态变更在发生时显示，不在流程结束后回放。

状态名中的英文是程序内部使用的稳定标识，括号中的中文说明阶段正在做什么：`pending` 待处理、`investigating` 调查订单、`evaluating` 按退款规则审核、`approved` 已批准、`rejected` 已拒绝。日志和最终轨迹同时显示两者，便于理解流程，也能和代码枚举对应。

## 课程演进

Lesson 14 是扩展分支，唯一代码起点为 Lesson 04 `lessons/lesson-04-loop-engineering`。本课选择性延续 AgentLoop、ToolRegistry、模型和结构化输出接口；Lesson 04 让模型根据观察动态决定下一步，本课新增固定状态机，把 Loop 限定在订单调查阶段，再由代码完成退款判断。Session、Memory 和 RAG 不是本课代码来源或运行依赖。

固定状态转移适合已知流程，但不能处理路径未知的开放任务；核心主线 Lesson 05 在另一条独立分支引入计划和动态重规划。本课不从该课复制代码。

## 本课边界

不执行真实退款、不连接支付系统、不持久化可恢复工作流状态，也不把政策判断交给模型。30 天规则和订单 fixture 仅作教学示例；调查调用仍受 AgentLoop 上限约束。