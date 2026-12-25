# Lesson 26：独立评估器与有限迭代优化

## 需求引子

Lesson 07 能根据工具错误和最终来源校验反馈，但结构与来源正确的答复仍可能漏掉任务要求。让同一生成轮次自评不能清晰区分“产出”和“验收”。本课是从 Lesson 07 分出的可选评估扩展。

## 核心原理

```mermaid
flowchart TD
    task["用户任务"] --> planner["Lesson 07 PlanningAgent"]
    planner --> tools["注册工具与真实观察"]
    tools --> draft["结构化首稿 + 来源检查"]
    draft --> evaluator["独立 Evaluator：任务 / 草稿 / 证据"]
    evaluator --> pass{"评估通过？"}
    pass -->|"是"| local["再次执行确定性来源校验"]
    local --> done["提交最终答复"]
    pass -->|"否且预算可用"| feedback["结构化 findings"]
    feedback --> revise["生成器依据 finding 修订"]
    revise --> evaluator
    pass -->|"否且预算耗尽"| exhausted["exhausted + 最后 findings"]
```

规划 Agent 与 Lesson 07 一样先调用工具并生成结构化答复。新增 evaluator 使用独立系统指令和上下文，只返回 `passed` 与 `findings`，不直接改写草稿；失败意见交回生成客户端修订。评估通过后，应用仍运行父课的工具来源检查。最大修订次数限制修订调用，不包含首稿。

## 模块与目录

- `app/evaluation/engine.py`：评估结果 schema、独立 evaluator 和有界修订循环。
- `app/planning/`、`app/feedback/`、`app/output/`：选择性承接父课规划执行、程序反馈和最终来源校验。
- `app/model/`、`app/context/`、`app/console.py`：承接模型协议、上下文和完整过程日志。
- `main.py`：默认真实模型流程；`--demo` 用本地固定响应串联父课规划与 evaluator。
- `tests/test_evaluation.py`：通过、修订、预算耗尽、非法评估协议和最终来源门槛的离线测试。

## 运行和测试

运行离线固定响应示例，无需 API Key：

```bash
cd lessons/lesson-26-evaluator-feedback-loop
./run.sh --demo
```

demo 依次执行订单工具查询、结构化答复和独立评估，并输出 `passed=True` 与 `Evaluation status: completed`。此 demo 展示通过路径；离线测试另行固定“遗漏交付日期→evaluator finding→修订→复评通过”及耗尽路径。

运行离线测试：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

默认模式使用两个独立 ModelClient 角色上下文，需在仓库根目录 `.local/.env` 配置：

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

代表性输入：

```text
Find the shipping status for ORD-1001
```

模型输出可能变化。稳定验收点是工具结果进入首稿生成上下文、evaluator 独立接收任务/草稿/证据、失败 findings 被传回生成器、有界复评，并由确定性来源检查作最后门槛。请求体、完整返回体和每轮过程事件由父课日志模块实时记录。

## 使用步骤与预期结果

1. 执行 `./run.sh --demo`，观察父课先执行 `lookup_order` 并校验来源；这保留 Lesson 07 的完整任务路径。
2. 观察 `独立 evaluator` 事件和 `passed=True`。demo 使用固定响应，所以每次都稳定通过。
3. 在离线测试中检查漏项场景：第一版草稿被 evaluator 以具体 finding 拒绝，生成器上下文包含该 finding，第二版补入 `2026-12-18` 后复评通过。
4. 检查耗尽测试：当评估器持续失败，只允许配置的修订次数，结果是 `exhausted`，不会打印成功摘要。

步骤 1 确保新机制不是脱离业务的单独样例；步骤 2 观察 evaluator 的独立角色；步骤 3、4 分别验证反馈是否改变输出以及上限是否真实生效。

## 课程中的承上启下

唯一代码父课是 Lesson 07。它提供 ContextBuilder、规划循环、真实工具观察、程序错误反馈和来源校验，不提供也不继承 Lesson 06 的上下文压缩；本课在其成功首稿后增加独立语义评估与有限迭代。相比父课只处理程序可判定的问题，本课可以发现 rubric 中列出的内容遗漏，但 evaluator 仍是模型判断，不是客观真值。

本课不做统计基准、评估数据集、模型评分校准或自动 rubric 优化。后续若需判断评估器本身是否可靠，应使用固定样本、独立标签和量化指标，而不是继续增加无界反思循环。

## 本课边界

- evaluator 只返回结构化通过状态与可操作 finding，不直接编辑草稿。
- 评估依据固定任务和可用证据；不声称消除模型偏差。
- 确定性来源校验不可由 evaluator 通过状态覆盖。
- 单测 mock 模型；真实调用仅发生在默认 CLI 路径。
