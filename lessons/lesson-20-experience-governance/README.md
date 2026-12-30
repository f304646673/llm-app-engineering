# Lesson 20：记忆整理与更新

## 需求引子

Lesson 15 会保存经过 final 来源验证的通用工具顺序，但相同任务的后续成功轨迹可能与旧经验冲突，重复来源也不会合并，过时经验会持续被检索。本课只在新轨迹已验证后更新记忆，并让退役版本退出后续上下文。

## 核心原理

```mermaid
flowchart TD
    task["输入任务"] --> retrieve["只检索 active 经验"]
    retrieve --> context["经验提示 + 当前工具说明"]
    context --> agent["Lesson 15 PlanningAgent 逐步规划"]
    agent --> final["final 来源校验"]
    final -->|"通过且有成功轨迹"| reconcile["治理：合并证据 / 冲突版本更新"]
    final -->|"失败"| reject["不写入经验"]
    reconcile --> old["旧版 superseded；或手动 obsolete"]
    old --> prune["保留上限内清理非活动历史"]
    prune --> next["未来检索只看到 active 版本"]
```

经验文件不保存任务原文、订单号、工具参数或模型摘要。检索沿用 Lesson 15 的确定性词项 Jaccard 相似度；同一概念由完全相同的规范化触发词识别。相同工具顺序合并来源，冲突时以最新已验证轨迹为 active 版本，旧版保留为 superseded。显式 obsolete 与非活动记录限量清理也由本地确定性规则完成。规划仍每轮执行一个工具，再把实际观察交回模型；来源校验失败直接终止，不触发自动修正。

## 模块边界

- `app/memory/experience.py`：承接父课的触发词提取、数据视图、经验提示契约和 v1 存储读取。
- `app/memory/governance.py`：状态转换、证据合并、冲突 supersede、obsolete、限量清理及 v2 原子写入。
- `app/planning/`：承接 Lesson 15 的逐步规划与 final 来源门槛。
- `main.py`：模型流程只检索 active 项；final 校验成功后治理写入并将 active 经验作为当前工具选择偏好。`--demo-governance` 提供无网络演示。
- `tests/`：mock 模型验证父课行为，另以临时文件覆盖治理状态和旧格式迁移。

## 配置与运行

先运行完全离线的治理演示，不需要 API Key：

```bash
cd lessons/lesson-20-experience-governance
./run.sh --demo-governance
```

运行离线单元测试：

```bash
cd lessons/lesson-20-experience-governance
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

完整模型流程仍由 Lesson 15 入口承接，需要仓库根目录 `.local/.env` 中的 `LLM_API_KEY` 和 `LLM_MODEL`；根目录 [README](../../README.md) 提供配置步骤。课程独立环境首次启动会自动创建；本课只用标准库：

```bash
cd lessons/lesson-20-experience-governance
./run.sh
```

在 `Task:` 提示处输入一条可直接运行的物流查询任务：

```text
Find shipping status for ORD-1001
```

只有成功完成工具调用并通过 final 来源检查后才会写入或治理经验；模型/API 失败不会触发经验更新。

## 代表性交互与预期结果

```bash
cd lessons/lesson-20-experience-governance
./run.sh --demo-governance
```

```text
Task family: shipping status
First verified trace: created
Repeated evidence: merged
Conflicting verified trace: superseded
Active sequence after conflict: ['lookup_shipment']
Matches after obsolete: 0
Retired records: 2
```

输出展示同一来源合并、冲突工具顺序 supersede 旧版本，以及 obsolete 后检索命中变为 0。演示使用临时目录，结束即清理，不会碰触 `.local/experiences.json` 或真实凭据。完整流程的稳定验收点是新 final 通过后存储状态变化、下一任务上下文仅能命中 active 记录。

## 课程演进

唯一代码起点是 Lesson 15：相同物流任务仍由同一个逐步 PlanningAgent、final 来源门槛和工具注册表处理；新增的是验证后的经验治理。它解决重复来源、冲突路线和永久活跃经验的问题。治理仍依赖词面触发词，无法准确判断语义漂移，治理策略也需要结合业务证据校准。

## 非目标

不使用模型裁决冲突、不保存未验证轨迹、不存储用户事实或精确任务状态，也不声称关键词能自动判断经验过期。latest verified wins 是明确的演示策略，不适用于所有业务冲突。