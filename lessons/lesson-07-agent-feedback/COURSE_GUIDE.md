运行时的 `/demo` 使用真实模型，不是离线模拟。输入 `/demo 2` 后，附加指令会引导模型先漏掉 `lookup_order` 来源；若模型遵循指令，检查器会把缺少来源的错误反馈给下一次请求，模型补齐后才显示最终答复。模型输出具有随机性，因此该演示不能保证每次触发目标错误；稳定验证请运行离线测试。
# Lesson 07：让 Agent 根据反馈有限修正

Lesson 05 能根据工具观察动态重规划，但工具执行失败或 final 来源校验不通过时，Agent 仍缺少可诊断的修正路径。本课直接扩展 Lesson 05 的规划循环，把应用可检查的问题追加为反馈；修正次数和总决策次数分别受限。Lesson 06 的上下文压缩是相邻主题，不是本课的代码依赖。

## 本课流程

```mermaid
flowchart TD
    task["用户输入任务或 /demo 场景"] --> context["Lesson 05 ContextBuilder 组装初始消息"]
    context --> model["请求模型规划或返回 final"]
    model --> action{"计划还是 final？"}
    action -->|计划| tool["应用执行计划第一步"]
    tool --> tool_result{"工具执行成功？"}
    tool_result -->|是| observation["记录工具观察并继续规划"]
    tool_result -->|否| tool_feedback["将可诊断工具错误加入上下文"]
    action -->|final| checker["检查来源是否等于成功执行的工具"]
    checker -->|通过| result["展示最终答复和来源"]
    checker -->|不通过| final_feedback["将缺少或多余来源反馈给模型"]
    observation --> limits["检查修正次数与模型决策上限"]
    tool_feedback --> limits
    final_feedback --> limits
    limits -->|尚有额度| context
    limits -->|额度耗尽| stop["失败退出，不显示成功答复"]
```

反馈只在当前任务中生效。修正上限默认是 2，模型决策上限为 6；两者独立计数。网络/API 错误和无效模型协议不会自动重试，工具观察与反馈按消息追加到后续请求。

## 核心数据结构

普通任务在 `Task:` 提示中输入：

```text
Find the shipping status for ORD-1001.
```

程序将规则、工具说明和用户任务组成初始消息；`/demo 2` 会另外把场景指令追加到程序预设的 system 内容中：

```python
[
    # 程序预设：规划规则、答复格式、工具说明；演示时再附加场景指令
    {"role": "system", "content": "...planning instructions... tool descriptions..."},
    # 用户自定义输入：普通任务文本；/demo 模式下入口替换为固定订单任务
    {"role": "user", "content": "Find the shipping status for ORD-1001"},
]
```

模型计划和最终答复仍使用 JSON 文本。final 对象中的 `summary` 字段存放面向用户的最终答复正文；本课不处理历史消息的缩短或整理。`FinalResponseChecker` 在结构解析之后，比较成功执行的工具名称与 `sources` 集合；若调用过 `lookup_order` 却漏掉该来源，会生成类似 `missing tool sources: lookup_order` 的反馈。反馈消息以 user 消息追加到后续上下文：

```python
[
    # 模型生成：未通过来源检查的 final 原文
    {"role": "assistant", "content": "{\"type\":\"final\",\"category\":\"shipping\",\"summary\":\"...\",\"sources\":[]}"},
    # 程序生成：来源检查器给出的具体失败原因和本次修正序号
    {
        "role": "user",
        "content": "Execution feedback (final_check, correction 1): missing tool sources: lookup_order. Revise your plan or response.",
    },
]
```

修正后的 final 必须重新通过结构解析和来源检查，才会展示为成功结果。
本课保留任务内的完整消息轨迹，不做字符预算检查或压缩；有界的决策次数和修正次数约束修正路径。工具执行异常也可以成为 `tool_error` 反馈，模型据此改用已注册工具。`AgentFeedback` 记录反馈类型、错误说明和修正序号；它不是跨任务经验记忆。修正后的 final 必须重新通过结构解析和来源检查，才会展示为成功结果。

每次模型输出位于 Chat Completions 响应的 `choices[0].message.content`。例如最终消息的外层响应：

```jsonc
{
    "id": "chatcmpl-example",
    "object": "chat.completion",
    "created": 1700000000,
    "model": "配置的模型名称",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "{\"type\":\"final\",\"category\":\"shipping\",\"summary\":\"订单 ORD-1001 正在运输中。\",\"sources\":[\"lookup_order\"]}"
            },
            "finish_reason": "stop"
        }
    ],
    "usage": {"prompt_tokens": 260, "completion_tokens": 45, "total_tokens": 305}
}
```

请求里的 `system` 和 `user` 分别承载程序预设规则与任务/应用反馈；返回里的 `assistant` 表示模型生成内容。示例中的 `finish_reason=stop` 说明该次生成正常结束，不代表应用校验已经通过。常见取值见 [Lesson 00 的说明](../lesson-00-minimal-call/COURSE_GUIDE.md#核心数据结构)；不同兼容服务可能存在差异。

## 运行时场景

运行时的 `/demo` 使用真实模型，不是离线模拟。输入 `/demo 2` 后，附加指令会引导模型先漏掉 `lookup_order` 来源；若模型遵循指令，检查器会把缺少来源的错误反馈给下一次请求，模型补齐后才显示最终答复。模型输出具有随机性，因此该演示不能保证每次触发目标错误；稳定验证请运行离线测试。
若模型持续给出无效来源，程序达到修正上限后会失败退出，不展示成功答复。`/demo 3` 把修正上限设为 1，便于观察额度耗尽。三个演示场景都需要先运行 `./run.sh`，再在 `Task:` 提示输入 `/demo 1`、`/demo 2` 或 `/demo 3`；每次启动只处理一项任务。

## 关键代码

下面的代码框架按入口、规划循环和反馈回填顺序摘自本课源码。`...` 表示省略日志和结果字段等非核心实现；代码展示工具错误与 final 校验失败如何汇入同一条有上限的修正路径。

```python
# main.py：修正次数与模型决策次数分开配置
...
agent = PlanningAgent(
    max_steps=6,
    max_corrections=correction_limit(demo_scenario)
    if demo_scenario is not None
    else 2,
)
...
result = agent.run(client, context_builder.build_messages(task), tool_registry)
...

# app/planning/engine.py：请求模型并处理计划、工具观察或 final
for model_step in range(1, self.max_steps + 1):
    raw_action = client.complete(current_messages)
    action = parse_planning_action(raw_action)

    if isinstance(action, SupportResponse):
        try:
            self.response_checker.check(
                action, [execution.name for execution in executions]
            )
        except FinalResponseValidationError as error:
            correction_attempts = self._add_feedback(
                corrections, current_messages, raw_action,
                "final_check", str(error), correction_attempts, secret,
            )
            continue
        return PlanningRunResult(...)

    if model_step == self.max_steps:
        raise PlanningLoopError(...)
    plans.append(action)
    next_step = action.steps[0]
    try:
        result = registry.execute(next_step.tool, next_step.arguments)
    except ToolExecutionError as error:
        correction_attempts = self._add_feedback(
            corrections, current_messages, raw_action,
            "tool_error", str(error), correction_attempts, secret,
        )
        continue
    ...  # 记录成功执行和观察，再将计划与观察追加到消息

# app/planning/engine.py：给可修正错误创建消息并执行上限检查
def _add_feedback(self, corrections, messages, raw_action,
                  kind, message, correction_attempts, secret):
    if correction_attempts >= self.max_corrections:
        raise CorrectionLimitError(...)
    correction_attempts += 1
    feedback = AgentFeedback(kind, message, correction_attempts)
    corrections.append(feedback)
    messages.extend([
        {"role": "assistant", "content": raw_action},
        {
            "role": "user",
            "content": (
                f"Execution feedback ({kind}, correction "
                f"{correction_attempts}): {message}. Revise your plan or response."
            ),
        },
    ])
    return correction_attempts

```

```mermaid
flowchart TD
    entry["main.py 配置 max_steps 与 max_corrections"] --> build["ContextBuilder 组装初始消息"]
    build --> request["请求模型并解析动作"]
    request --> action{"plan 还是 final？"}
    action -->|final| check["FinalResponseChecker 校验工具来源"]
    check -->|通过| success["返回检查通过的答复"]
    check -->|失败| final_error["生成 final_check 反馈"]
    action -->|plan| limit{"是否到模型决策上限？"}
    limit -->|是| stop["抛出 PlanningLoopError"]
    limit -->|否| execute["执行计划首步"]
    execute --> tool_result{"工具执行结果？"}
    tool_result -->|成功| observe["记录工具观察并追加计划与结果"]
    tool_result -->|ToolExecutionError| tool_error["生成 tool_error 反馈"]
    observe --> request
    final_error --> correction{"修正次数是否已耗尽？"}
    tool_error --> correction
    correction -->|是| failed["抛出 CorrectionLimitError"]
    correction -->|否| append["回填 assistant 响应与 user 反馈"]
    append --> request
```

**两种可诊断反馈：** [engine.py](app/planning/engine.py) 将 final 来源校验失败标记为 `final_check`，将白名单工具执行错误标记为 `tool_error`。两者都保留模型原响应，并把具体错误追加为 user 消息；模型下一轮可以修订计划或答复。不能诊断或修正的 API、协议错误不会走这条修正路径。

**双重上限：** `max_steps` 限制所有模型决策轮数，`max_corrections` 只限制处理反馈的次数。修正额度耗尽时 `_add_feedback()` 抛出 `CorrectionLimitError`；仍输出计划而非 final 且决策额度耗尽时抛出 `PlanningLoopError`。只有重新通过来源检查的 final 才会成为成功结果。

**完整轨迹：** 本课把成功工具观察与可修正错误直接追加到当前消息列表，供下一次模型决策读取；不压缩历史，也不维护跨任务状态。

## 课程递进与边界

本课唯一代码起点是 Lesson 05，保留 ContextBuilder、规划、工具执行和结构化最终答复，并新增工具错误/final 来源检查反馈及独立修正上限。Lesson 06 的上下文压缩是相邻能力，不是本课的代码或运行时依赖。本课不对最终答复内容做语义真实性校验、不重试模型 API 错误，也不把经验保存到下一任务；跨任务复用经验由后续扩展课程处理。

## 总结

有限反馈让 Agent 不只记录失败，还能尝试根据具体原因改变计划或答复。程序负责发现可验证的问题、提供反馈并限制重试；它不把模型再次回答视为天然正确，修正结果仍须通过原有校验。