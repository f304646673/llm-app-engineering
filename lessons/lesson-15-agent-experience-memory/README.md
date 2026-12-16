# Lesson 15：Agent 经验记忆与可复用技能

## 需求引子

Lesson 07 能在当前任务内根据工具错误或 final 校验反馈修正行动，但新任务仍从头开始。本课把成功轨迹中可复用的工具顺序提炼成经验，让相似任务在规划时能参考此前验证过的做法。

## 核心原理

```mermaid
flowchart TD
    task["输入任务"] --> retrieve["关键词检索已验证经验"]
    retrieve --> context["经验提示 + 当前工具说明组装上下文"]
    context --> agent["Lesson 07 PlanningAgent 执行计划并处理反馈"]
    agent --> final["final 来源校验"]
    final -->|"通过且有成功工具轨迹"| save["仅保存通用触发词、工具顺序和来源证据"]
    final -->|"失败"| reject["不写入经验"]
    save --> next["下一次相似任务可检索"]
```

经验文件不保存任务原文、订单号、工具参数或模型摘要。检索使用确定性的词项 Jaccard 相似度和最少共享词数；它是可解释的基线，不是语义搜索。命中的经验只作为参考注入 system context，模型仍需针对当前输入重新生成参数并通过 Lesson 07 的工具和 final 检查。

## 模块边界

- `app/memory/experience.py`：经验数据契约、关键词归一、相似度检索、原子 JSON 持久化和上下文呈现。
- `app/planning/`、`app/feedback/`、`app/context/`、`app/tools/`、`app/model/`：选择性承接 Lesson 07 的计划执行、反馈修正、上下文管理、工具、模型和最终来源校验。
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

第一次运行时输入：

```text
Task: Find shipping status for ORD-1001
```

如果模型成功查询订单并提交引用实际工具的 final，应用会在检查通过后显示“已保存通过 final 来源校验的通用任务经验”。它只保存 `shipping`、`status` 等触发词、工具名顺序和来源名，不保存 `ORD-1001` 或完整任务。

再次运行并输入相似任务：

```text
Task: Check the shipping status for ORD-1002
```

达到阈值时会显示检索命中，并在首个 `[LLM上下文]` 的 system 消息中包含 `Verified experience hints` 和已验证工具顺序。模型仍要使用当前任务的订单号；经验中的工具步骤不能替代实时工具结果。改问退款政策等不相关任务时，不会向模型注入这条配送经验。模型措辞不固定，稳定验收点是上下文命中、参数来自当前任务、final 来源通过后才写入。

本课经验保存在 `lessons/lesson-15-agent-experience-memory/.local/experiences.json`，仅供本地运行使用，且被 Git 忽略。文件损坏会明确报错，不会自动覆盖。

## 课程演进

唯一代码起点是 Lesson 07：承接它的计划/重规划、执行反馈、上下文预算和 final 来源验证；相较起点新增跨任务经验检索与持久化。Lesson 12 的持久化方式只作为接口契约参考，本课不复制用户事实 Memory，也不把用户偏好混入程序性经验。它解决相似任务重复从零规划的问题；关键词检索仍无法可靠判断复杂语义或经验是否过时，Lesson 20 将进一步处理重复、冲突、更新和淘汰。

## 非目标

不训练模型、不自动保存未验证轨迹、不存储用户事实或精确任务状态，也不声称简单关键词匹配具备语义理解能力。