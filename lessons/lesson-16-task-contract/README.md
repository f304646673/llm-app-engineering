# Lesson 16：目标澄清与任务契约

## 需求引子

Lesson 05 的规划器能拆解开放任务，但原始请求可能缺少必要信息或完成条件。订单物流任务没有订单号时，系统不应猜测查询对象；开始规划前要先补齐信息并声明验收条件。

## 核心原理

```mermaid
flowchart TD
    request["输入任务请求"] --> clarify{"订单/物流任务有合法订单号？"}
    clarify -- "没有" --> ask["询问订单号"]
    ask --> clarify
    clarify -- "有或不需要" --> contract["生成目标、约束、假设、成功条件"]
    contract --> context["契约写入规划请求 user context"]
    context --> planner["Lesson 05 规划并执行首个动作"]
    planner --> final["校验结构化答复与工具来源"]
    final --> result["展示摘要和契约目标"]
```

契约不是模型生成的自由文本，而是本地确定性规则根据用户请求组装的数据对象。模型收到契约后负责规划和执行；父课已有的工具白名单、工具观察和 final 来源验证仍然有效。

## 模块边界

- `app/task/contract.py`：抽取订单标识、判断是否需要澄清，并定义可渲染的契约字段。
- `app/planning/`、`app/context/`、`app/tools/`、`app/model/`、`app/output/`：选择性承接 Lesson 05 的规划和执行流程。
- `main.py`：完成一次澄清后再调用规划器；无效回答不会创建模型客户端。
- `tests/`：离线验证澄清顺序和契约是否进入首次实际模型请求。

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

```text
Task: Check shipping status
A valid order ID is required for an order or shipping task.
Order ID (for example ORD-1001): ORD-1001
[LLM上下文] ... role=user content="Task contract: { goal, constraints, assumptions, success_criteria, order_id }"
Agent planning steps: 2
Task goal: Check shipping status
Summary: The order is shipped.
Sources: lookup_order
```

若用户仍未提供 `ORD-1234` 格式的编号，程序以输入错误退出，不调用模型。成功条件是首个请求包含完整任务契约、订单标识来自用户补充、final 来源继续由父课校验；模型的摘要文字可能变化。

## 课程演进

本课唯一代码起点是 Lesson 05，承接开放任务规划、工具执行、上下文组装和结构化 final。Lesson 05 直接规划原始请求；本课新增契约前置步骤，确保目标、约束、假设和成功条件在规划前明确。Lesson 07 的验证契约仅作为数据思想参考，Lesson 15 经验不是前置依赖。本课只实现订单示例的一次澄清，不提供通用表单引擎；Lesson 17 会继续处理任务已明确后如何从不断扩大的工具目录发现合适能力。

## 非目标

不实现任意领域的语义歧义检测，不让模型修改验收条件，也不引入 Session、Memory、Workflow 或多轮表单框架。