# 功能规格：lesson-14-workflow-state-machine

状态：已验证

## 问题

Lesson 04 的 Loop 允许模型动态选择下一工具，适用于信息探索；但退款等固定业务流程需要明确阶段、合法转移和确定性决策，不能由模型自由跳步。

## 用户场景

作为客服团队，我需要按明确步骤核验退款申请，保证每个申请都经过订单查询和政策判断，并能说明批准或拒绝原因。

## 目标

- 新增一个小型退款 Workflow 状态机，明确阶段和合法转移。
- 在调查阶段复用 Lesson 04 的有界 AgentLoop 与 Lesson 03 的订单工具，收集事实。
- 由确定性代码按示例规则作决定，并以结构化结果展示。

## 非目标

- 不提交真实退款、不连接支付系统、不持久化可恢复工作流状态。
- 不把政策判断交给模型，也不引入工作流框架或通用规划器。

## 功能要求

- **FR-1：** 流程状态依次为 `pending -> investigating -> evaluating -> approved|rejected`，禁止跳过或逆向转移。
- **FR-2：** investigating 阶段使用 Lesson 04 AgentLoop 发起订单查询；若模型直接返回 final 而未请求工具，应用必须通过白名单查询指定订单作为回退。政策只接受工具返回的订单记录作为判断依据。
- **FR-3：** 示例规则：商品未使用、订单已送达且送达不超过 30 天时批准；否则拒绝并给出原因。找不到订单时明确拒绝或返回可诊断结果，不由模型猜测。
- **FR-4：** 单次退款请求返回状态轨迹、决定及原因；不写入跨请求状态。
- **FR-5：** 非法输入、缺少订单工具结果、Loop 超限或工具错误不得绕过状态机规则。

## 验收标准

- **AC-1：** 对符合规则的订单，执行路径为 pending -> investigating -> evaluating -> approved。
- **AC-2：** 对未使用条件不满足、超过 30 天、未送达或不存在订单，确定性地产生拒绝结果和原因。
- **AC-3：** 非法状态转移被拒绝；调查阶段的工具选择仍受 Lesson 04 max_steps 限制。
- **AC-4：** 状态转移、各分支、入口集成均通过离线测试，无外部 API 调用。

## 约束

- 唯一代码父课为 Lesson 04；选择性继承有界 AgentLoop、ToolRegistry、ModelClient、结构化响应解析和 console。
- 不携带 Session、Memory 或 RAG；本课入口只处理一笔退款调查。
- Workflow 用标准库 Enum/dataclass 实现，政策判断由确定性代码完成。
- README 说明相对 Lesson 04 动态 Loop 的边界，并将 Lesson 05 描述为处理路径未知任务的独立分支；课程文档不得把 Trace 写成顺序后继，因为 Trace 属于横向工程能力。

## 失败场景

- 模型未请求 `lookup_order` 时，应用必须回退到白名单查询；无效 order_id、非法 unused 输入、错误订单结果、Loop 超限和不合法状态转移都应有可读错误，不得误报批准。

## 依赖与待确认问题

- 无外部依赖；示例退款政策和订单 fixture 仅用于教学，不代表真实业务建议。

## 通用实时流程日志

- **FR-LOG：** 沿用前课通用 ModelClient/ToolRegistry 流程日志；工作流各状态转移中发生的模型请求、响应与工具执行按真实时间顺序展示，不在工作流结束后重放。
- **AC-LOG：** 离线工作流测试验证日志事件与状态/边顺序一致，失败路径仍能看到失败原因；TTY 颜色/flush、非 TTY 无 ANSI、凭据不泄漏。

## 验证方式

- 离线测试：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 运行检查：`bash -n run.sh`、`test -x run.sh`，并通过 mock 模型演示批准和拒绝路径。