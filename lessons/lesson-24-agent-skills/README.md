# Lesson 24：Agent Skills：Skill 包契约与渐进加载

## 需求引子

Lesson 15 能复用经验证的通用触发词和工具顺序，但经验条目不是由作者维护的完整流程说明，也没有按任务选择并加载说明/参考资料的运行机制。本课是从 Lesson 15 分出的可选扩展，唯一代码父课为 Lesson 15。

## 核心原理

```mermaid
flowchart TD
    task["用户任务"] --> catalog["SkillCatalog 只读 SKILL.md 元数据"]
    catalog --> selection["ModelClient 选择名称或 null"]
    selection --> chosen{"选中了已发现 Skill?"}
    chosen -- "是" --> load["只加载所选正文和声明的 references"]
    chosen -- "否" --> base["不注入 Skill 内容"]
    load --> context["ContextBuilder 合并 Skill 背景与工具说明"]
    base --> context
    context --> planner["PlanningAgent 生成有序计划"]
    planner --> tools["ToolRegistry 执行订单/配送工具"]
    tools --> final["校验实际工具来源并输出结果"]
```

每个包以 `skills/<skill-name>/SKILL.md` 为入口。frontmatter 使用 JSON 对象语法（属于 YAML 语法子集），本课用标准库解析 `name`、`description` 和可选 `references`。首次选择时只向模型发送名称和描述；模型选中本地 Skill 后，加载器才读取完整说明及明确列出的 Markdown 参考资料。完整内容随后与父课工具描述一同加入规划上下文。

这三步共同构成 Skill 包的发现和渐进加载生命周期：元数据让能力可被挑选，选中后再把具体程序性知识提供给规划器。工具执行与最终来源校验仍由 Lesson 15 承接的模块负责。

## 模块与目录

- `app/skills/catalog.py`：解析 Skill 元数据、发现本地包、验证路径并按需加载所选正文和参考资料。
- `app/skills/selector.py`：用模型在轻量目录中选择已发现 Skill 或返回 `null`，拒绝未知名称和额外字段。
- `app/context/`、`app/model/`、`app/planning/`、`app/feedback/`、`app/output/`、`app/tools/`、`app/console.py`：选择性承接 Lesson 15 的上下文、模型、规划/反馈、来源校验、工具和实时日志流程。
- `skills/shipping-status/`：示例 Skill，说明订单查询、真实 tracking number handoff 和配送状态解释。
- `tests/`：元数据解析、路径验证、选择输入隔离和 mock LLM 端到端测试。

## 运行和测试

真实运行需要仓库根目录 `.local/.env` 中的模型配置；`LLM_BASE_URL` 可省略并使用默认地址。配置示例：

```dotenv
LLM_API_KEY=your_api_key_here
LLM_MODEL=your_model_name_here
LLM_BASE_URL=https://api.example.com/v1
```

首次在仓库根目录创建本地配置：

```bash
mkdir -p .local
cp -n .env.example .local/.env
```

编辑 `.local/.env` 后运行课程：

```bash
cd lessons/lesson-24-agent-skills
./run.sh
```

离线测试使用 mock 模型，不需要 API Key：

```bash
cd lessons/lesson-24-agent-skills
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

本课不新增第三方依赖；`run.sh` 会准备独立虚拟环境、加载根目录本地配置并以前台方式运行。

## 使用步骤与预期结果

运行 `./run.sh` 后输入：

```text
Find shipping status for ORD-1001
```

正常情况下可观察到两个模型阶段。第一阶段的实际请求体只包含当前任务及 `shipping-status` 的名称/描述，不包含 Skill 正文和参考资料；模型选择它后，流程日志才显示按需加载。第二阶段的规划上下文包含 Skill 操作说明和配送状态参考资料。规划器随后使用 `lookup_order` 查询订单，从结果取得 `TRK-1001`，再把该值交给 `lookup_shipment`；最终 `Sources` 仅列出实际成功执行的工具。

模型回复不确定，可能选择 `null`，这时流程不加载 Skill 内容，仍可使用 Lesson 15 的基础工具规划能力。稳定验收点是：选择请求不带包正文、只有选中的 Skill 内容进入下一阶段、配送参数来自订单工具结果，且最终来源通过校验。若模型返回目录外名称或错误协议，流程会在加载资源和执行工具之前失败。

这样安排先展示轻量目录、再展示完整上下文的差异；最后接上真实工具流程，证明 Skill 不只是被读取的文件，而会影响当前任务的执行步骤。

## 课程中的承上启下

唯一代码起点是 Lesson 15。它提供模型客户端、Context、PlanningAgent、反馈修正、本地工具和最终来源校验。本课省略其 `memory/experience.py`：Lesson 15 回答“过去哪些通用步骤经验证有效”，本课回答“某项作者维护能力由哪些说明/资料构成，以及何时加载”。相同的物流任务因此从“经验影响计划顺序”变为“模型先发现 Skill、再把选中流程加载进规划上下文”。

Lesson 17 的工具发现管理可执行工具目录，Lesson 18 的 MCP 处理工具服务协议；Skill 包提供指导 Agent 如何组织任务和使用已有工具的说明，不替代两者。本课不从 Lesson 17/18 复制代码，也不要求它们作为前置。

当前实现只选择一个本地 Skill，不支持多 Skill 组合、远程分发或复杂版本治理；这些是后续可选扩展，不属于本课主概念。

## 本课边界

不实现 Skill 市场、远程安装、脚本自动执行、复杂版本兼容、用户事实记忆或多 Skill 编排；不把模型生成的选择当作有效依据，只有本地目录中的准确名称可被接受。
