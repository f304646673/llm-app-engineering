# Lesson 27：单请求工具调用的人工审核门

## 需求引子

Lesson 03 已能解析模型提出的单次工具调用，并通过白名单注册表校验参数后执行。对于需要人工确认的操作，应用必须在执行边界前展示提案，让人批准、修改参数或拒绝；这个决定应发生在当前请求中，而不是把一次简单工具调用扩展成长任务系统。

## 核心原理

```mermaid
flowchart TD
    user["用户输入"] --> context["ContextBuilder + 工具描述"]
    context --> model["ModelClient"]
    model --> parse["解析工具提案或最终答复"]
    parse -->|"final"| final["结构化答复"]
    parse -->|"tool_call"| proposal["展示工具名和参数"]
    proposal --> decision{"人工决定"}
    decision -->|"approve"| registry["ToolRegistry 校验并执行"]
    decision -->|"modify"| edited["替换参数"]
    edited --> registry
    decision -->|"reject"| stop["结束请求，不执行工具"]
    registry --> result["工具结果进入后续模型请求"]
    result --> final
```

审核回调位于 `complete_with_one_tool` 的解析与注册表执行之间。批准沿用原参数；修改只替换参数，并仍交给 `ToolRegistry` 校验；拒绝直接结束当前请求，不执行工具，也不发起第二次模型请求。若模型直接返回最终答复，则跳过审核。

## 模块边界

- `app/context/`、`app/model/`、`app/output/`、`app/tools/`：选择性承接 Lesson 03 的上下文、模型协议、结构化答复、工具解析/注册/单次执行和流程日志。
- `app/review/approval.py`：新增 approve、modify、reject 决策校验，不负责持久化或执行工具。
- `main.py`：将审核回调接入单请求入口；`--demo` 使用固定模型响应离线展示三种结果。
- `tests/`：覆盖审核协议、执行顺序、参数校验、最终答复旁路和命令行演示。

## 运行和测试

无需真实 API Key 即可运行确定性演示：

```bash
cd lessons/lesson-27-human-review-gate
./run.sh --demo
```

批准场景沿用 `ORD-1001` 并执行一次；修改场景将订单号改为 `ORD-1002`，结果中应显示修改后的参数；拒绝场景的执行次数为 0。演示使用固定模型响应，不访问网络。

运行真实模型交互时，在仓库根目录的 `.local/.env` 配置非真实示例值：

```bash
LLM_API_KEY=<your-api-key>
LLM_MODEL=<your-model>
LLM_BASE_URL=<your-compatible-api-base-url>
```

随后启动：

```bash
./run.sh
```

在 `You:` 提示处输入下面这条请求：

```text
请查询订单 ORD-1001 的状态和预计送达日期。
```

模型系统指令提供了工具调用的精确 JSON 结构，工具描述提供 `lookup_order(order_id: string)` 契约；因此预期流程是模型提出订单查询，终端先显示工具名和参数，再提示审核。批准时输入：

```text
approve
```

工具执行结果会进入第二次模型请求，随后输出订单状态摘要。若要观察修改路径，在审核提示处输入：

```text
modify
```

然后输入新的参数对象：

```text
{"order_id":"ORD-1002"}
```

审核日志和工具执行日志应显示 `ORD-1002`；若输入 `reject`，请求会立即结束且没有工具执行日志。模型生成内容具有非确定性，稳定验收点是审核发生在工具执行前、修改值经过注册表校验、拒绝不产生工具结果。

离线测试命令：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 课程谱系

唯一代码起点是 Lesson 03。它在同一客服场景中会立即执行合法工具提案；本课选择性承接其 ContextBuilder、ModelClient、工具动作协议、`complete_with_one_tool`、白名单注册表和流程日志，只在注册表执行前增加人工决策回调。这样同一请求可明确表现批准原参数、批准修改参数和拒绝零副作用三种结果。

本课解决工具执行前缺少人类确认的问题，但只支持单用户、单次调用、进程内同步审核；不保存待审数据，也不支持退出后恢复或多人审批。若以后确实需要跨进程暂停与恢复，可单独研究 Lesson 21 的 checkpoint 能力；它不是本课的代码依赖。更复杂的审批策略和外部工作流留作未来扩展。
