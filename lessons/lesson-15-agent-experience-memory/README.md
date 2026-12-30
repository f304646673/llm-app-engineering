# Lesson 15：Agent 经验记忆与程序性经验复用

## 需求引子

Lesson 05 已能根据工具观察逐步规划和执行，但每个新任务仍从头开始。本课把成功轨迹中可复用的工具顺序提炼成经验，让相似任务在规划时能参考此前验证过的做法。

## 核心原理

```mermaid
flowchart TD
    task["输入任务"] --> retrieve["关键词检索已验证经验"]
    retrieve --> context["经验提示 + 当前工具说明组装上下文"]
    context --> agent["模型提出下一步计划"]
    agent --> choose{"经验建议工具在当前候选中?"}
    choose -- "是" --> preferred["优先选择经验建议工具"]
    choose -- "否" --> fallback["选择模型提出的首步"]
    preferred --> execute["执行一个工具"]
    fallback --> execute
    execute --> observe["实际观察进入下一次模型请求"]
    observe --> agent
    agent --> final["完成后检查 final 来源"]
    final -->|"通过且有成功工具轨迹"| save["只保存通用触发词、工具顺序和来源证据"]
    final -->|"失败，不重试"| reject["不写入经验"]
    save --> next["下一次相似任务可检索"]
```

经验文件不保存任务原文、订单号、工具参数或模型摘要。检索使用确定性的词项 Jaccard 相似度和最少共享词数；它是可解释的基线，不是语义搜索。每轮模型可以提出候选步骤，但执行器只选择并执行一个工具，再把实际观察交给模型重新规划。经验只会在当前模型提议中优先选择匹配工具，不回放历史参数；建议工具不在候选中时，记录偏离并回退到模型首步。final 来源集合不等于成功执行工具集合时立即失败，不进行自动修正，也不保存经验。

## 模块边界

- `app/memory/experience.py`：经验数据契约、关键词归一、相似度检索、原子 JSON 持久化和上下文呈现。
- `app/planning/`、`app/context/`、`app/tools/`、`app/model/`：选择性承接 Lesson 05 的逐步规划、上下文、工具和模型接口；`planning/source_checker.py` 只负责 final 来源门槛，不提供自动修正。
- `main.py`：任务开始时检索经验，在 final 校验成功后才保存工具轨迹。
- `tests/`：使用 mock 模型验证经验存储及两次任务之间的真实上下文变化，不访问网络。

## 配置与运行

真实模型调用需要仓库根目录 `.local/.env` 中的 `LLM_API_KEY` 和 `LLM_MODEL`，根目录 [README](../../README.md) 提供配置步骤。课程独立环境首次启动会自动创建；有第三方依赖时会安装本课 `requirements.txt`：

```bash
cd lessons/lesson-15-agent-experience-memory
./run.sh
```

离线测试不需要 API Key：

```bash
cd lessons/lesson-15-agent-experience-memory
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互与预期结果

先启动程序：

```bash
cd lessons/lesson-15-agent-experience-memory
./run.sh
```

第一次在 `Task:` 提示后输入：

```text
Find shipping status for ORD-1001. Look up the order first, then use its returned tracking number to check the shipment.
```

预期会看到 `lookup_order` 执行后，真实工具观察（包含 tracking number）进入下一次模型请求；模型再提出 `lookup_shipment`，最终只在来源集合准确时输出摘要并保存通用经验。持久化只包含触发词、成功工具顺序和来源名，不包含 `ORD-1001`、原始任务或工具参数。逐步请求让下一步参数来自刚观察到的事实，而不是应用对整批计划做隐式绑定。

再次运行并输入相似任务：

```text
Find shipping status for ORD-1002. Look up the order first, then use its returned tracking number to check the shipment.
```

这两次输入只更换订单号；检索会先移除订单号，因此触发词完全相同，可稳定达到相似度阈值。第二次运行应看到检索命中日志，并在首轮 system context 中看到 `Verified experience hints`。规划器只会在模型当前候选中优先选择符合经验顺序的工具；具体计划仍由模型生成。改问退款政策等不相关任务时，不会注入配送经验。模型/API、工具或 final 来源校验失败时运行会停止，不做自动修正，也不保存该次经验。

本课经验保存在 `lessons/lesson-15-agent-experience-memory/.local/experiences.json`，仅供本地运行使用，且被 Git 忽略。文件损坏会明确报错，不会自动覆盖。

## 课程演进

唯一代码起点是 Lesson 05：承接逐步规划、工具执行、观察驱动重规划和 ContextBuilder。本课新增跨任务经验检索与持久化，并只在 final 来源校验通过后保存成功轨迹。经验记录仅包含通用触发词、工具顺序和来源证据。关键词检索仍无法可靠判断复杂语义或经验是否过时，后续 Lesson 20 增加经验合并、冲突更新和淘汰治理。

## 非目标

不训练模型、不自动保存未验证轨迹、不存储用户事实或精确任务状态，也不声称简单关键词匹配具备语义理解能力。