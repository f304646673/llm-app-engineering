# Lesson 12：Agent 上下文管理与压缩

## 需求引子

Lesson 11 的 Agent 会把先前计划、工具调用和观察追加到后续请求。任务变长后，完整轨迹占用的上下文会不断增加；直接截断可能丢掉当前目标或验证过的事实。

## 核心原理

```mermaid
flowchart TD
    request["应用准备含任务历史、计划和工具结果的消息"] --> count["上下文管理器统计正文字符数"]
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
    action -- "返回最终答复" --> final["应用显示答复并把摘要写入当前 Session"]
```

本课用字符数作为离线可复现的预算近似，不声称等价于模型 tokenizer。压缩不调用模型：只保留可结构化恢复的任务状态，舍弃旧动作轨迹，并报告压缩次数与前后字符数。

## 模块与目录

- `app/context/agent_context.py`：预算检查、结构化压缩和超限错误。
- `app/planning/engine.py`：每次模型决策前调用上下文管理器，并返回压缩统计。
- `app/console.py`：在每次模型请求前展示管理器准备后的消息，并同步输出 Agent 阶段事件。
- `app/planning/`、`app/tools/`：继承 Lesson 11 的计划/重规划和白名单工具。
- `main.py`：`/plan <task>` 显示压缩次数与本轮请求的前后字符数；`AGENT_CONTEXT_MAX_CHARS` 提供启动预算，默认 8192；`/context-budget [字符数]` 可在运行中查询或调整预算。

## 运行和测试

```bash
cd lessons/lesson-12-agent-context-management
AGENT_CONTEXT_MAX_CHARS=4096 ./run.sh
```

上面的命令把初始预算设为 4096 个字符。`run.sh` 会在启动时加载仓库根目录 `.local/.env`：若其中也设置了 `AGENT_CONTEXT_MAX_CHARS`，该值会覆盖命令前缀的初始值。程序启动后可通过预算命令调整当前 Python 进程的 `AGENT_CONTEXT_MAX_CHARS`，立即影响后续 `/plan`；不带数值时显示当前值，非法值不会覆盖现有预算。运行时修改不会写回 `.local/.env`，退出后重新启动仍按启动配置读取。若要固定初始预算，请把下面各项单独一行写入仓库根目录 `.local/.env`，再单独运行 `./run.sh`。将模型配置占位符替换为自己的值：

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

1. 按“运行和测试”中的配置行设置初始预算并启动；输入用户 ID。
2. 在当前 Session 中进行几轮较长的对话，累积历史后设置预算：

    ```text
    /context-budget 2048
    ```

   然后查询当前值：

    ```text
    /context-budget
    ```

   应显示 `Agent context budget: 2048 characters.`，新预算不需要重启。
3. 提交规划任务：

    ```text
    /plan Track ORD-1001
    ```

   观察 `[流程]` 中的 `压缩=True` 和字符数变化；Agent 仍应使用订单观察生成物流计划。若仍显示 `压缩=False`，可把预算调低后重试：

    ```text
    /context-budget 1024
    ```

   若提示必要状态超过预算，则调高数值后重试：

    ```text
    /context-budget 3072
    ```

示例输出字段如下，具体字符数取决于实际消息：

```text
[流程] 第 1 次 LLM 上下文组装完成，消息数=...
[流程] 第 1 次 LLM 上下文消息[...] role=system content="...instructions... Background: ...tools..."
[流程] 第 1 次 LLM 上下文消息[...] role=user content="Track ORD-1001"
[流程] 第 1 次 LLM 上下文已准备：压缩=True，字符数 <before>-><after>，目标=...
[流程] 第 1 次 LLM 请求开始，当前上下文消息数=...
[流程] LLM 响应解析为计划：goal=Track ORD-1001；下一工具=lookup_order，arguments=...
[流程] 调用工具 lookup_order，入参=...
[流程] 工具 lookup_order 返回：...
[流程] 已将模型计划和工具观察加入下一次 LLM 上下文：Tool result for lookup_order: ...
[流程] 第 2 次 LLM 上下文消息[...] role=assistant content="...previous plan..."
[流程] 第 2 次 LLM 上下文消息[...] role=user content="Tool result for lookup_order: ..."
[流程] 第 2 次 LLM 请求开始，当前上下文消息数=...
Agent planning steps: 3
Context compression: 1 time(s), <before> -> <after> characters
Summary: Order ORD-1001 is in transit.
```

每条 `[流程]` 消息在对应模型请求或工具步骤发生时立即输出；TTY 中为洋红色，重定向时为纯文本。将当前任务输入和结构化状态分开保留，使压缩后仍能继续规划；逐条显示实际待发消息和压缩统计，让上下文如何变化及“压缩是否发生”可观察。设置过低时应明确失败，而不是通过丢弃事实伪造成功。

## 课程中的承上启下

本课继承 Lesson 11 的计划、逐步重规划和工具观察；与 Lesson 11 完整追加轨迹的行为相比，本课在预算接近上限时用目标、最新计划和已验证事实替换旧动作记录。Lesson 04 的短期 Memory 是会话对话历史，Lesson 05 的长期 Memory 是用户事实，本课管理的是当前 Agent 任务的工作上下文，不替代前两者。

本课只负责管理和压缩上下文；工具错误或任务检查失败时，Agent 仍需学会改变行动。Lesson 13 将引入基于反馈的有限修正和结果验证。

## 本课边界

本课不做跨任务经验记忆、checkpoint 持久化、分支搜索或失败纠错；不使用 tokenizer，也不自动生成语义摘要。超预算的必要状态会显式报错。