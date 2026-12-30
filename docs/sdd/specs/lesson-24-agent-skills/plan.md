# 实施计划：lesson-24-agent-skills

## 起点

- 课程定位：扩展课 Lesson 24，不属于 Agent 核心必修主线。
- `LESSONS.md` 中登记的代码起点：Lesson 04。
- 唯一直接演化父课：Lesson 04 有界工具循环。
- 选择理由：Lesson 04 已有模型、Context、白名单工具、每轮真实观察回传和决策上限；这些能力足以让 Skill 指导真实的多步工具任务。Skill 包是本课唯一新增主题。
- 必须保持的接口/模块：Lesson 04 的 `Settings`、`ModelClient.complete(messages)`、`ContextBuilder`、`app/console.py` 输出契约、`AgentLoop.run()`、结构化 final 契约及本地工具注册/执行协议。
- 选择性复制：`app/config.py`、`console.py`、`context/`、`model/`、`loop/`、`output/`、`tools/`、`run.sh` 及 `requirements.txt`；只保留完整 Skill 使用流程所需模块。
- 省略：显式多步骤计划层、经验顺序偏好、跨任务经验存储、最终来源集合门槛、反馈重试和上下文压缩；不复制其他 Lesson 源码。

## 设计
- `main.py`：读取任务，发现元数据，进行模型 Skill 选择；只加载选中包，再把 Skill 背景、父课工具描述和任务交给 `AgentLoop`。未选择时仍走父课原有工具循环。

- 新增 `app/skills/catalog.py`：Skill 描述/包数据契约、只读 frontmatter 的发现、严格重复名检查、选中后的包正文与参考资料加载及路径校验。
- 新增 `app/skills/selector.py`：用父课 `ModelClient` 将任务与轻量 Skill 目录交给模型；严格解析 `{"skill": "name"}` 或 `{"skill": null}`，拒绝未知名称和额外字段。
- 新增 `skills/shipping-status/SKILL.md` 和 `references/shipping-status.md`：用可观察的订单/配送场景演示加载前后的 Context 差异。
- `tests/`：保留所选父课模块的针对性离线测试；新增 registry、selector 和端到端编排测试，全部 mock 模型、不访问网络。
- 无第三方依赖；通过父课 `run.sh` 模式自动创建隔离 venv 并加载根 `.local/.env`。

## 增量演进

Lesson 04 是唯一代码父课。仅复制完整流程所需的配置、模型、上下文、有界 loop、输出和工具模块。Skill discovery/selection/loading 由新增的 `app/skills/` 实现；不带入显式规划协议、跨任务经验、反馈或最终来源门槛。Skill 与工具目录、远程工具服务的边界只在本课自身的契约中说明，不复制其他 Lesson 源码或增加运行时依赖。
不修改继承的 ModelClient、AgentLoop、工具注册表或日志行为；将 Skill 内容作为普通 Context background 输入。AgentLoop 每轮至多执行一个工具，并在下一轮请求中包含前一步实际观察；结构化 final 按继承的 parser 校验，不增加来源集合门槛或自动修正重试。

Skill 契约使用 `SKILL.md` 的 YAML frontmatter JSON 语法子集，以标准库 `json` 解析。frontmatter 只支持 `name`、`description`、`references`；发现阶段逐行读取到 frontmatter 结束，不读取正文。选择器只获得名称/描述；加载器仅在有效选择后读取相应 Skill 正文与显式列出的包内 Markdown 资源。任何被选中引用的路径越界或缺失都显式失败。


## 通用流程日志

- 复用父课 `app/console.py`；Skill 选择请求和工具循环请求均使用同一 `ModelClient`，其实际 HTTP 请求体/返回体完整输出并遮盖凭据。
- 选择器在调用模型前记录当前阶段；ModelClient 输出实际待发 body。父课 AgentLoop 展示循环上下文，工具注册表输出实际调用参数、结果或失败。
- Skill selector 拒绝无效选择后不加载包资源，不执行工具；不在流程结束后回放详细轨迹。

## 风险与决定

- frontmatter 只支持 JSON 对象语法这一 YAML 子集；格式错误显式失败，不尝试宽松解析。
- 初始目录发现必须只触及元数据；若扫描时读入 Skill 正文会破坏渐进加载的核心验收，因此以逐行读取至 frontmatter 终止符实现。
- 一个课程覆盖包契约、选择和渐进加载，但它们是同一 Skill 生命周期；不纳入市场、远程分发、脚本执行、复杂版本治理或多格式兼容。
- Skill 选择由 LLM 决定，但后续只接受本地发现目录中的名称；测试通过 mock 固定选择结果。
- Lesson 04 的动作协议是 `tool_call`/`final`，与 Skill 选择协议相互独立；两类请求复用同一个 `ModelClient`，不会把 Skill 目录或正文混入选择阶段之外的上下文。

## 验证计划

- 针对性测试：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 启动检查：`bash -n run.sh`、`test -x run.sh`、缺少配置时确认退出码为 2 且未发起请求。
- 运行验证：通过 mock 的命令行交互确认 LLM 选择、selected-only 加载、父课工具调用与最终合并；独立运行 `./run.sh` 作为需要真实凭据的用户入口，不在实现验证中调用真实 API。
- 环境/差异检查：`git check-ignore .local/.env .venv/`、`git diff --check`。
