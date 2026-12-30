# 功能规格：lesson-24-agent-skills

状态：已验证

## 问题

Lesson 04 已能在有界工具循环中处理多步任务，并把真实工具结果交回模型；但没有可发现、可按需加载的作者维护任务说明和参考资料。若把所有专门流程都放进常驻上下文，会把无关内容一并发送给模型。

## 用户场景

作为 Agent 应用开发者，我希望把一类任务的操作说明和参考资料封装为可发现的 Skill，并且只在当前任务选中它时加载完整内容，以便 Agent 按可检查的专门流程完成任务，同时避免无关 Skill 内容占用上下文。

## 目标

- 定义本课最小 Skill 包：`skills/<name>/SKILL.md`，包含 `name`、`description` 和明确声明的 `references`。
- 发现阶段只解析 Skill 的元数据；将紧凑目录交给模型选择一个已发现的 Skill 或返回不选择。
- 严格校验模型选择；仅在选择有效 Skill 后加载其正文及声明的参考资料。
- 将选中的 Skill 内容组合进 Lesson 04 的工具循环 Context，使其实际指导工具调用；后续调用必须使用前序工具的真实观察。
- 对损坏的元数据、未知 Skill、无效引用路径和缺失资源给出明确错误。
- 保留标准库实现、真实模型默认路径及不需要 API 的离线测试。

## 非目标

- 不实现 Skill 市场、远程分发、版本治理、跨进程状态或通用插件平台。
- 不实现多种互不兼容的 Skill 格式或完整 YAML 解析器。
- 不实现工具注册/发现、跨任务经验记忆、显式计划排序或额外的最终来源一致性门槛；Skill 只提供任务说明和参考资料。
- 不自动执行包中的脚本；本课只加载 Markdown 说明和声明的 Markdown 参考资料。

## 功能要求

- **FR-1：** Skill 包位于独立的本地目录，`SKILL.md` 使用 YAML frontmatter；本课支持 JSON 对象形式的 frontmatter，字段为 `name`、`description`、可选 `references`，并使用 Python 标准库 JSON parser 校验。
- **FR-2：** 目录发现按稳定顺序枚举 Skill，只读取 frontmatter，不把未选择 Skill 的正文或参考资料放入模型上下文。
- **FR-3：** Skill 选择请求只发送任务和可发现 Skill 的 `name`/`description`；模型必须返回严格 JSON，且只可选择目录中存在的名称或 `null`。
- **FR-4：** 仅加载选中 Skill 的 Markdown 正文和 `references` 列表中的文件；引用必须是包目录内的相对 Markdown 路径，不得路径穿越或指向不存在的文件。
- **FR-5：** 选中 Skill 的说明和引用内容作为显式背景进入 Lesson 04 的有界工具循环；未选择 Skill 时仍可以使用原有工具完成任务。
- **FR-6：** 模型选择和工具循环均通过继承的 `ModelClient`；实际请求体、响应体和工具事件按发生顺序输出，凭据不泄露。
- **FR-7：** 离线测试 mock 模型，覆盖元数据发现、只加载所选包、引用校验、非法模型选择拒绝和 Skill 内容进入实际工具循环上下文。

## 验收标准

- **AC-1：** 给定含 `shipping-status` 的本地 Skill 目录，发现结果包含名称和描述；尚未选择前，参考资料正文不出现在选择请求中。
- **AC-2：** 给定模型选择 `shipping-status`，运行时仅加载该 Skill 的正文及声明的配送参考资料，未选择 Skill 的正文和资源不进入选择请求或后续循环上下文。
- **AC-3：** 对“查询 ORD-1001 物流”的 mock LLM 流程，选择 Skill 后，第一条循环请求包含 Skill 操作说明/参考资料；每轮最多执行一个工具，订单工具的实际观察进入下一次请求，配送工具使用订单工具返回的 tracking number，最终结构化答复通过解析。
- **AC-4：** 模型选择未知 Skill、额外字段或错误 JSON 时，拒绝选择并且不加载任何 Skill 内容或执行工具。
- **AC-5：** 路径穿越、包外引用、缺失引用和无效 frontmatter 均产生可诊断错误。
- **AC-LOG：** 离线测试验证选择与工具循环的实际请求顺序、ModelClient 完整请求/响应日志、工具调用和结果顺序、非 TTY 无 ANSI、凭据不泄露；继承的日志测试覆盖 TTY 颜色与 flush。
- **AC-6：** 代表性交互通过 `./run.sh` 完成模型选择、按需加载与父课工具循环；`./run.sh` 不带凭据时清晰退出，离线测试不需要 API Key。

## 约束

- Python，优先标准库；本课不新增第三方依赖。
- 定位为扩展课 Lesson 24，唯一直接演化父课为 Lesson 04。
- 选择性承接 Lesson 04 的 `config`、`console`、`context`、`model`、`loop`、`output`、`tools` 模块；不引入显式规划协议、最终来源一致性门槛、自动纠错重试或上下文压缩。
- Lesson 17/18 仅为概念边界参考，不作为代码来源或运行依赖；不跨 Lesson 导入。
- 从仓库根 `.local/.env` 读取 `LLM_API_KEY`、`LLM_MODEL` 等配置，不在代码或测试中存储真实凭据。
- 模型选择与工具循环复用父课 `ModelClient`、`app/console.py`、`AgentLoop` 和工具注册表日志边界。

## 失败场景

- Skill 根目录不存在或没有 Skill：清晰报告空目录；选择器不得虚构 Skill。
- frontmatter 无效或字段类型不符：发现失败并指明包路径。
- 模型选择格式错误或名称不在目录：拒绝运行后续 Skill 加载与工具执行。
- 引用路径绝对、含 `..`、解析到包外或目标缺失：拒绝加载，不静默跳过。
- 模型 API、工具循环或结构化 final 失败：沿用父课错误处理，不伪造成功结果或写入持久状态。

## 依赖与待确认问题

- 无第三方依赖。frontmatter 采用 JSON 对象语法（属于 YAML 语法子集），将解析范围限制在本课需要的字段；如未来要求接受任意 YAML，再单独评估依赖。
- 使用仓库现有 `shipping-status` 本地模拟工具流程作为示例，不连接真实业务系统。

## 验证方式

- 在本课 `.venv/` 运行 `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 运行 `bash -n run.sh`、`test -x run.sh`、`git check-ignore .local/.env .venv/` 和 `git diff --check`。
- 使用 mock 客户端验证 Skill 选择输入只含描述、后续循环输入含选中包内容，并验证真实工具执行/handoff。
- 不触发真实 API 请求；默认入口缺配置检查不应产生网络请求。
