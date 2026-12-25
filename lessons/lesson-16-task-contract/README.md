# Lesson 16：目标澄清与任务契约

## 需求引子

Lesson 05 的规划器能拆解开放任务，但原始请求可能缺少必要信息或完成条件。订单物流任务没有订单号时，系统不应猜测查询对象；开始规划前要先补齐信息并声明验收条件。

## 核心原理

```mermaid
flowchart TD
    request["输入自然语言任务"] --> intake["LLM intake：结合注册工具契约抽取目标/输入"]
    intake --> state{"clarify / ready / unsupported"}
    state -- "clarify" --> ask["展示模型生成的问题"]
    ask --> answer["读取用户回答并追加到 intake 上下文"]
    answer --> intake
    state -- "ready" --> validate["程序校验必填字段、格式和注册工具名"]
    validate --> contract["生成目标、约束、假设、成功条件"]
    contract --> context["契约写入规划请求 user context"]
    context --> planner["Lesson 05 规划并执行首个动作"]
    planner --> final["校验结构化答复与工具来源"]
    final --> result["展示摘要和契约目标"]
    state -- "unsupported/无效" --> stop["说明原因并停止，不启动规划器"]
```

自然语言里哪些信息缺失由 LLM intake 根据用户请求和注册工具契约动态判断，并生成具体澄清问题；不预置“缺订单号就固定问某句话”的模板。程序负责校验 intake JSON、只接受注册工具、按工具必填字段和正则格式验证已知输入，并检查缺项能否由已选前置工具产出。LLM 不能把缺少必填参数的任务直接标记为 ready。只有契约通过这些确定性检查后，PlanningAgent 才会启动；契约中的稳定约束和成功条件由应用代码提供。

## 模块边界

- `app/task/contract.py`：严格解析 intake 的 `clarify`、`ready`、`unsupported` JSON 状态，并按工具 schema 校验契约完整性。
- `app/task/intake.py`：复用 ModelClient 发起动态 intake，展示模型生成的问题、收集回答并限制澄清轮数。
- `app/tools/registry.py`：为 intake 暴露每个工具的必填输入格式及可产出的字段。
- `app/planning/`、`app/context/`、`app/tools/`、`app/model/`、`app/output/`：选择性承接 Lesson 05 的规划和执行流程。
- `main.py`：完整契约通过校验后才启动规划器；intake 与规划共用已配置的 ModelClient。
- `tests/`：离线验证工具 schema 进入 intake、动态多轮上下文、ready 门控及无效输入拒绝。

## 运行和测试

```bash
cd lessons/lesson-16-task-contract
./run.sh
```

真实模型调用需要根目录 `.local/.env` 中的 `LLM_API_KEY` 和 `LLM_MODEL`。独立环境与配置步骤见仓库根目录 [README](../../README.md)。离线测试不需要 API Key：

```bash
cd lessons/lesson-16-task-contract
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互

在程序的 `Task:` 提示中输入以下任务正文：

```text
Check shipping status
```

示例交互日志：

```text
[LLM请求体] ... messages 包含注册工具契约及原始任务
[LLM返回体] ... {"status":"clarify","missing_field":"order_id","question":"Which order number should I check?",...}
[流程] 任务缺少 order_id；向用户澄清：Which order number should I check?
Clarification: ORD-1001
[LLM请求体] ... intake 上下文追加问题和用户回答 ORD-1001
[LLM返回体] ... {"status":"ready","goal":"Check shipping status for ORD-1001",...}
[流程] 任务契约已校验完成
[LLM上下文] ... role=user content="Task contract: { goal, tools, known_information, constraints, assumptions, success_criteria }"
Agent planning steps: 2
Task goal: Check shipping status
Summary: The order is shipped.
Sources: lookup_order
```

问题由模型依据注册工具契约生成，措辞和追问字段可随任务变化。若用户回答格式不符，程序会在 ready 响应校验阶段拒绝，且不启动规划器；若请求不受注册工具支持或 intake 协议无效，同样会明确停止。稳定验收点是：intake 请求包含工具输入/输出契约、澄清答案进入下一轮、缺失必填项不能通过 ready 校验、完整契约进入规划请求；模型回答和摘要文字可能变化。

## 课程演进

本课唯一代码起点是 Lesson 05，承接开放任务规划、工具执行、上下文组装和结构化 final。Lesson 05 直接规划原始请求；本课新增 LLM intake 和契约校验，在规划前动态澄清工具必需输入、明确目标与成功条件。Lesson 07 的验证契约仅作为数据思想参考，Lesson 15 经验不是前置依赖。本课以订单工具展示 schema 驱动的动态澄清，不提供任意领域的通用表单引擎；Lesson 17 会继续处理任务已明确后如何从不断扩大的工具目录发现合适能力。

## 非目标

不承诺模型对任意领域语义判断无误；不允许模型选择未注册工具或放宽程序定义的成功条件，也不引入 Session、Memory、Workflow 或通用多轮表单框架。