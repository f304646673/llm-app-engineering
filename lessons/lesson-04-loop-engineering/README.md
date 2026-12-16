# Lesson 04: Loop engineering

## 需求引子

Lesson 03 能执行一次工具调用，但“先查订单、再查物流”的问题需要把第一项结果交回模型，由它选择下一步并继续处理。

## 核心原理

```mermaid
flowchart TD
    context["应用组合任务输入与工具说明"] --> request["ModelClient 请求大模型判断下一步"]
    request --> action{"模型返回工具请求还是 final？"}
    action -- "工具请求" --> limit{"本轮是否达到最大模型步数？"}
    limit -- "否" --> validate_tool["应用校验工具名和参数"]
    validate_tool --> tool["执行白名单工具"]
    tool --> observation["把工具请求和结构化结果追加到消息"]
    observation --> request
    limit -- "是" --> stop["停止执行并报告步数上限"]
    action -- "final" --> validate["解析并校验结构化最终答复"]
    validate --> display["显示结构化答复"]
```

循环允许 `lookup_order` 和 `lookup_shipment`，每轮由应用校验工具名和参数。默认最多 3 次模型决策（包括最终答复轮）；达到上限后仍请求工具时，应用在执行前终止。最终响应仍符合 Lesson 02 的 `category`、`summary`、`sources` 契约。

## 模块与目录

- `app/output/parser.py`：沿用 Lesson 02 的结构化 JSON 解析器、响应数据对象和验证异常。
- `app/loop/engine.py`：本课新增的有界模型—工具循环与执行轨迹。
- `app/tools/`：继承工具协议并增加物流查询 fixture。
- `app/console.py`、`app/context/`、`app/model/`、`app/output/`：延续 Lesson 03 的日志、上下文、模型客户端和结构化响应能力。
- `main.py`：处理一条输入，展示最终结构化答复和模型步数；不保存跨轮状态。

## 运行和测试

```bash
cd lessons/lesson-04-loop-engineering
python -m venv .venv
./run.sh
```

运行需在仓库根目录 `.local/.env` 配置模型参数。离线测试无需 API Key：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 课程中的承上启下

本课唯一代码父课是 Lesson 03，继承其工具协议、白名单分发、上下文构造、ModelClient、日志和直接结构化回答。Lesson 02 的 parser 契约通过 Lesson 03 承接，不作为第二个代码起点。本课解决单次调用无法处理依赖前一步结果的任务；先查询订单取得 tracking number，再查询物流，最后生成答复，可以观察工具结果逐轮进入模型上下文。

Lesson 03 的控制流只有一次工具调用；本课新增 AgentLoop，但限定模型决策轮数，避免无界执行。本课仍让模型动态选择下一步，无法清晰保证退款等固定业务必须遵守的阶段和分支；Lesson 14 将引入由代码控制的 Workflow/状态机。示例工具只读取本地 fixture。

## 使用步骤与预期结果

1. 在仓库根目录 `.local/.env` 配置 `LLM_API_KEY` 和 `LLM_MODEL`，然后启动：

    ```bash
    cd lessons/lesson-04-loop-engineering
    python -m venv .venv
    ./run.sh
    ```

2. 输入需要订单和物流信息的问题：

    ```text
    You: Track order ORD-1001
    Agent steps: 3
    [流程] 工具调用开始 name=lookup_order arguments={"order_id": "ORD-1001"}
    [流程] 工具执行完成 name=lookup_order result={... "tracking_number": "TRK-1001" ...}
    [流程] 工具调用开始 name=lookup_shipment arguments={"tracking_number": "TRK-1001"}
    [流程] 工具执行完成 name=lookup_shipment result={... "status": "in_transit" ...}
    Category: shipping
    Summary: ...
    Sources: None
    ```

模型可能选择少于两次工具调用，回答措辞也会变化；稳定的预期是工具轨迹按模型请求执行、每次结果进入下一轮，决策步数不超过 3，最终响应通过 parser 并显示。每次启动只处理一条输入，不保留跨轮历史。离线测试不需要 API Key：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 流程日志

每轮请求前以青色 `[LLM上下文]` 输出实际消息，ModelClient 返回后以绿色 `[LLM响应]` 输出归一文本；ToolRegistry 在执行时以洋红色 `[流程]` 输出工具调用及结果。之后的请求会展示包含前序工具观察的新上下文。只在答复末尾保留步数摘要，不重复回放详细轨迹。所有事件逐条刷新，重定向时保留标签但无 ANSI；API Key 会遮盖。

## 本课边界

本课不实现长期自主规划、重试恢复、多 Agent 或固定业务状态机；工具调用仅限本地只读 fixture。Loop 上限按模型决策轮计数，最后一轮仍是工具请求时不会执行它。