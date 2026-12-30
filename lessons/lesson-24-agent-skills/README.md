# Lesson 24：Agent Skills：Skill 包契约与渐进加载

## 需求引子

Lesson 04 已能在有界循环中调用工具并把真实结果交回模型，但缺少可发现、可按需加载的任务说明与参考资料。本课把作者维护的能力封装为 Skill，并且只在当前任务选中时加载完整内容；唯一代码父课为 Lesson 04。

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
    context --> loop["Lesson 04 AgentLoop 请求下一动作"]
    loop --> action{"工具请求还是 final？"}
    action -->|tool_call| tools["校验并执行一个已注册工具"]
    tools --> observation["真实观察追加到下一轮消息"]
    observation --> loop
    action -->|final| final["解析结构化客服答复"]
```

每个包以 `skills/<skill-name>/SKILL.md` 为入口。frontmatter 使用 JSON 对象语法（属于 YAML 语法子集），本课用标准库解析 `name`、`description` 和可选 `references`。首次选择时只向模型发送名称和描述；模型选中本地 Skill 后，加载器才读取完整说明及明确列出的 Markdown 参考资料。完整内容随后与父课工具描述一同加入工具循环上下文。

这三步共同构成 Skill 包的发现和渐进加载生命周期：元数据让能力可被挑选，选中后再把具体操作说明提供给模型。随后 Lesson 04 的 `AgentLoop` 继续使用 `tool_call`/`final` 协议，每轮最多执行一个工具，并把真实观察加入下一轮消息；Skill 内容因此会影响当前任务，而不是只被读取后丢弃。

## 模块与目录

- `app/skills/catalog.py`：解析 Skill 元数据、发现本地包、验证路径并按需加载所选正文和参考资料。
- `app/skills/selector.py`：用模型在轻量目录中选择已发现 Skill 或返回 `null`，拒绝未知名称和额外字段。
- `app/loop/`、`app/context/`、`app/model/`、`app/output/`、`app/tools/`、`app/console.py`：选择性承接 Lesson 04 的有界循环、上下文、模型、结构化响应、工具和实时日志流程。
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

正常情况下可观察到 Skill 选择和工具循环两个阶段。选择请求只包含当前任务以及 `shipping-status` 的名称/描述，不包含正文和参考资料；模型选中后才加载这些内容。随后循环上下文带有 Skill 操作说明与配送参考，模型请求 `lookup_order`，收到真实结果后再请求 `lookup_shipment`，并把结果中的 `TRK-1001` 用作参数。模型最后返回结构化答复；模型措辞和调用轮数可能变化。

模型回复不确定，可能选择 `null`，这时流程不加载 Skill 内容，但仍可使用 Lesson 04 的基础有界工具循环。稳定验收点是：选择请求不带包正文、只有选中的 Skill 内容进入后续循环上下文、配送参数来自订单工具的真实观察。若模型返回目录外名称或错误协议，流程会在加载资源和执行工具之前失败。

这样安排先展示轻量目录、再展示完整上下文的差异；最后接上真实工具流程，证明 Skill 不只是被读取的文件，而会影响当前任务的执行步骤。

## 课程中的承上启下

唯一代码起点是 Lesson 04。它提供模型客户端、Context、有界工具循环、结构化 final 和本地工具。本课保留这条多步任务闭环，只新增作者维护的 Skill 包、轻量目录发现、严格选择及选中后加载。相同的物流任务因此从“模型直接使用工具循环”变为“模型先发现并加载相关 Skill，再按 Skill 说明使用工具”。

Lesson 17 的工具发现管理可执行工具目录，Lesson 18 的 MCP 处理工具服务协议；Skill 包提供指导 Agent 如何组织任务和使用已有工具的说明，与工具发现和服务互操作形成不同但可组合的能力。

当前实现只选择一个本地 Skill，不支持多 Skill 组合、远程分发或复杂版本治理；这些是后续独立扩展，不属于本课主概念。Lesson 04 的循环上限仍约束模型请求次数。

## 本课边界

不实现 Skill 市场、远程安装、脚本自动执行、复杂版本兼容、用户事实记忆或多 Skill 编排；不把模型生成的选择当作有效依据，只有本地目录中的准确名称可被接受。
