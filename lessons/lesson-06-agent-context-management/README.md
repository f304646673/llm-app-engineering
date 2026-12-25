本课只负责管理和压缩上下文；工具错误或任务检查失败时，Agent 仍需学会改变行动。Lesson 07 在教学编号上紧随本课，但其唯一代码起点是 Lesson 05：它增加基于反馈的有限修正和结果验证，不继承本课的上下文压缩实现。
# Lesson 06：Agent 上下文管理与压缩

## 需求引子

Lesson 05 的 Agent 会把先前计划、工具调用和观察追加到后续请求。任务变长后，完整轨迹占用的上下文会不断增加；直接截断可能丢掉当前目标或验证过的事实。

## 核心原理

```mermaid
flowchart TD
    request["应用准备当前任务、计划和工具结果消息"] --> count["上下文管理器统计正文字符数"]
    budget["/context-budget 查询或更新运行时预算"] --> count
    count --> within{"是否超过配置的字符预算？"}
    within -- "没有超过" --> full["保留完整消息轨迹"]
    within -- "超过预算" --> compact["生成压缩状态：当前任务、最新计划、已验证观察"]
    compact --> replace["用压缩状态替换旧对话和动作记录"]
    replace --> recount["重新统计压缩后消息字符数"]
    recount --> fits{"目标、计划和观察都能放入预算？"}
    fits -- "能" --> model["将保留的上下文发送给大模型"]
    fits -- "不能" --> stop["报告上下文超限，不请求模型也不丢弃事实"]
    full --> model
    model --> action{"大模型返回计划还是最终答复？"}
    action -- "返回计划" --> update["应用记录新计划和工具观察"]
    update --> request
    action -- "返回最终答复" --> final["应用显示结构化答复"]
```

本课用字符数作为离线可复现的预算近似，不声称等价于模型 tokenizer。压缩不调用模型：只保留可结构化恢复的任务状态，舍弃旧动作轨迹，并报告压缩次数与前后字符数。

## 工程中的上下文压缩策略

压缩策略要按任务需要选择，不存在适用于所有 Agent 的单一算法。下面用订单 `ORD-1001` 追踪作为例子：

| 策略 | 如何处理历史 | 示例与取舍 |
| --- | --- | --- |
| 滑动窗口/截断（本地） | 只保留最近若干条消息或字符。 | 保留最近的 `lookup_shipment` 结果，较早的订单号或查询依据可能被丢掉；实现简单、可预测，但不保证保留关键事实。 |
| 抽取式压缩（本地） | 按关键词、规则或相关性评分，从原文挑选句子/字段，不生成新语义。 | 从旧轨迹抽出“订单 ORD-1001 的 tracking number 是 TRK-1001”和“物流状态为 in_transit”；避免生成式改写，但抽取规则可能漏掉隐含关系。 |
| 结构化状态压缩（本课实现，本地） | 由程序从已解析状态重建紧凑消息，保留目标、最新计划和已验证工具观察，替换旧动作轨迹。 | 见下方 Before/After；字段边界明确、离线可重复，但只能保留程序明确建模的状态。 |
| LLM 摘要（模型生成） | 把较长历史交给模型改写成较短自然语言摘要。 | 例如生成“已找到订单 ORD-1001，物流单号 TRK-1001，当前计划确认配送状态。”表达灵活，但可能遗漏或扭曲事实，且消耗额外模型调用和延迟；需保留来源并验证关键信息。 |
| 分层/递归摘要（常用 LLM，也可混合规则） | 先分别压缩多个历史片段，再合并片段摘要，形成更短的高层摘要。 | `20 轮对话 -> 4 段摘要 -> 1 段任务摘要`，适合很长轨迹；逐层摘要可能累积信息损失，需要关键事实校验或保留原始记录。 |
| 检索式上下文（本地或外部存储） | 保存完整记录，每轮只检索与当前任务相关的片段放进上下文。 | 查询“Track ORD-1001”时，只取订单与物流结果；减少本轮注入量，但本身不压缩原记录，效果取决于检索召回。 |

本课算法的一个示意输入与输出如下。旧的 assistant/tool 往返被移除；system 指令仍保留，任务和结构化状态组合成新的 user 消息：

```text
Before:
user: Track ORD-1001
assistant: call lookup_order
tool: {"tracking_number":"TRK-1001","status":"shipped"}
assistant: plan lookup_shipment(TRK-1001)

After:
Task context: Track ORD-1001
Compressed execution state:
{"goal":"Track ORD-1001","current_plan":{"tool":"lookup_shipment","arguments":{"tracking_number":"TRK-1001"}},"verified_observations":[{"tool":"lookup_order","result":{"tracking_number":"TRK-1001","status":"shipped"}}]}
```

实际代码只在当前待发上下文超过预算时执行这一步；必要状态压缩后仍超预算，就明确报错，不调用 LLM 来“再总结一次”。若以后要尝试生成式摘要、分层摘要或检索策略，应作为独立扩展选择并与本课的结构化状态方案比较，而不是把它们误记为当前实现。

## 模块与目录

- `app/context/agent_context.py`：预算检查、结构化压缩和超限错误。
- `app/planning/engine.py`：每次模型决策前调用上下文管理器，并返回压缩统计。
- `app/console.py`：在每次模型请求前展示管理器准备后的消息，并同步输出 Agent 阶段事件。
- `app/planning/`、`app/tools/`：继承 Lesson 05 的计划/重规划和白名单工具。
- `main.py`：每条普通输入作为独立任务；`AGENT_CONTEXT_MAX_CHARS` 提供启动预算，默认 8192；`/context-budget [字符数]` 可在运行中查询或调整后续任务的预算。

## 运行和测试

```bash
cd lessons/lesson-06-agent-context-management
AGENT_CONTEXT_MAX_CHARS=4096 ./run.sh
```

上面的命令把初始预算设为 4096 个字符。`run.sh` 会在启动时加载仓库根目录 `.local/.env`：若其中也设置了 `AGENT_CONTEXT_MAX_CHARS`，该值会覆盖命令前缀的初始值。程序启动后可通过预算命令调整当前 Python 进程的 `AGENT_CONTEXT_MAX_CHARS`，立即影响后续独立任务；不带数值时显示当前值，非法值不会覆盖现有预算。运行时修改不会写回 `.local/.env`，退出后重新启动仍按启动配置读取。若要固定初始预算，请把下面各项单独一行写入仓库根目录 `.local/.env`，再单独运行 `./run.sh`。将模型配置占位符替换为自己的值：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
AGENT_CONTEXT_MAX_CHARS=4096
```

首次运行会自动创建本课 `.venv`；如果系统没有 venv 支持，由于本课无第三方依赖，脚本会警告并使用系统 Python。预算必须足以容纳 system 指令、当前任务和必要执行状态。离线测试不需要 API Key：

```bash
PYTHON=.venv/bin/python
if [[ ! -x "$PYTHON" ]]; then PYTHON=python3; fi
PYTHONPATH=. "$PYTHON" -m unittest discover -s tests -v
```

## 使用步骤与预期结果

1. 按“运行和测试”中的配置行设置初始预算并启动，然后查询当前预算：

    ```text
    /context-budget 2048
    ```

    命令应显示 `Agent context budget: 2048 characters.`，新预算立即生效，不需要重启。
2. 提交一个独立规划任务：
2. 程序显示 `Task >` 后，提交一个独立规划任务：

    ```text
    Track ORD-1001
    ```

    每轮请求前都会出现预算检查。若待发消息字符数不超过预算，会看到“未超限，保留完整消息轨迹”；这时没有发生压缩，是因为触发条件未满足。默认预算为 8192，普通短任务通常不会触发。想观察压缩，可继续降低预算并提交多步任务；只有“完整历史字符数 > 预算”且重建后的必要状态能放进预算时才会压缩：

    ```text
     /context-budget 1535
    ```

    压缩发生时，日志会先显示实际字符数和预算，再说明策略：保留 system 指令、当前任务输入、目标、最新计划及所有已验证工具观察，用结构化状态替代旧 assistant/tool 轨迹；不调用 LLM 生成摘要。随后 `[LLM上下文]` 会逐条显示真正发给模型的压缩后消息。模型生成长度会变化，因此 1535 只是本地示例预算；若没有触发，可根据日志降低预算或换更长的多步任务。若必要状态自身仍超过预算，程序会明确报错且不会请求模型，调高预算后重试：

    ```text
    /context-budget 3072
    ```

示例输出字段如下，具体字符数取决于实际消息：

```text
...前两次模型请求、工具调用和观察日志...
[流程] 第 3 次上下文压缩触发：待发消息 1545 字符 > 预算 1535 字符。
[流程] 压缩方法：保留 system 指令、当前任务输入、目标、最新计划及全部 2 条已验证工具观察；用结构化状态替代旧 assistant/tool 轨迹，不调用 LLM 生成摘要。
[流程] 压缩结果：1545 -> 1525 字符。
[LLM上下文] 第 3 次 LLM 上下文组装完成，消息数=2
[LLM上下文] 第 3 次 LLM 上下文消息[1/2] role=system content="...instructions... Background: ...tools..."
[LLM上下文] 第 3 次 LLM 上下文消息[2/2] role=user content="Task context: ... Compressed execution state: ..."
[流程] 第 3 次 LLM 上下文已准备：压缩=True，字符数 1545->1525，目标=...
[流程] 第 3 次 LLM 请求开始，当前上下文消息数=2
[LLM响应] 第 3 次 LLM 响应 content="{\"type\":\"final\",...}"
Agent planning steps: 3
Context compression: 1 time(s), <before> -> <after> characters
Summary: Order ORD-1001 is in transit.
```

上下文按发送顺序逐条输出为青色 `[LLM上下文]`，归一模型响应以绿色 `[LLM响应]` 输出，压缩和工具阶段事件使用洋红色 `[流程]`；TTY 下逐条刷新，重定向时无 ANSI。预算日志展示每轮检查值，触发日志解释比较条件和压缩保留策略，随后逐条显示实际待发消息；因此可区分“预算充足而未压缩”和“压缩后继续请求”。设置过低时应明确失败，而不是通过丢弃事实伪造成功。

## 课程中的承上启下

本课唯一代码父课是 Lesson 05，继承其计划、逐步重规划、ContextBuilder、ModelClient、结构化响应、日志和工具协议。本课只增加字符预算与结构化状态压缩：预算接近上限时用目标、最新计划和已验证事实替换旧动作记录；不依赖 Session、Memory、RAG 或 Workflow。运行示例通过长规划轨迹展示压缩前后上下文的变化。

本课只负责管理和压缩上下文；工具错误或任务检查失败时，Agent 仍需学会改变行动。Lesson 07 将引入基于反馈的有限修正和结果验证。

## 本课边界

本课不做跨任务经验记忆、checkpoint 持久化、Session 历史、分支搜索或失败纠错；不使用 tokenizer，也不自动生成语义摘要。超预算的必要状态会显式报错。