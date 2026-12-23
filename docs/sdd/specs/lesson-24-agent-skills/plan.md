# 实施计划：lesson-24-agent-skills

## 起点

- 课程定位：扩展课 Lesson 24，不属于 Agent 核心必修主线。
- `LESSONS.md` 中登记的代码起点：Lesson 15。
- 唯一直接演化父课：Lesson 15 Agent 经验记忆。
- 选择理由：Lesson 15 已组合模型调用、Context、规划/反馈循环和本地工具流程；新课的缺口是把经验条目升级为可发现且按需加载的作者维护 Skill 包。
- 必须保持的接口/模块：Lesson 15 的 `Settings`、`ModelClient.complete(messages)`、`ContextBuilder`、`app/console.py` 输出契约、`PlanningAgent.run()`、final 来源校验和本地工具注册/执行协议。
- 选择性复制：`app/config.py`、`console.py`、`context/`、`model/`、`planning/`、`feedback/`、`output/`、`tools/`、`run.sh` 及 `requirements.txt`。
- 省略：`app/memory/`、经验数据和保存流程；不复制任何其他 Lesson 的源代码。

## 设计

- 新增 `app/skills/catalog.py`：Skill 描述/包数据契约、只读 frontmatter 的发现、严格重复名检查、选中后的包正文与参考资料加载及路径校验。
- 新增 `app/skills/selector.py`：用父课 `ModelClient` 将任务与轻量 Skill 目录交给模型；严格解析 `{"skill": "name"}` 或 `{"skill": null}`，拒绝未知名称和额外字段。
- 新增 `skills/shipping-status/SKILL.md` 和 `references/shipping-guide.md`：用可观察的订单/配送场景演示加载前后的 Context 差异。
- 更新 `main.py`：读取任务，发现元数据，进行模型 Skill 选择；只加载选中包，再把 Skill 背景、父课工具描述和任务交给 `PlanningAgent`。未选择时走父课原有工具规划路径。
- `tests/`：保留所选父课模块的针对性离线测试；新增 registry、selector 和端到端编排测试，全部 mock 模型、不访问网络。
- 无第三方依赖；通过父课 `run.sh` 模式自动创建隔离 venv 并加载根 `.local/.env`。

## 增量演进

Lesson 15 是唯一代码父课。仅复制本课完整流程所需的配置、模型、上下文、规划、反馈、输出及工具模块。父课的 `memory/experience.py` 与经验写入路径对 Skill discovery/loading 非必需，明确省略。Lesson 17 工具发现和 Lesson 18 MCP 只用于区分 Skill 内容与工具协议，不复制其代码或增加运行时依赖。

Skill 契约使用 `SKILL.md` 的 YAML frontmatter JSON 语法子集，以标准库 `json` 解析。frontmatter 只支持 `name`、`description`、`references`；发现阶段逐行读取到 frontmatter 结束，不读取正文。选择器只获得名称/描述；加载器仅在有效选择后读取相应 Skill 正文与显式列出的包内 Markdown 资源。任何被选中引用的路径越界或缺失都显式失败。

不修改继承的 ModelClient、PlanningAgent、工具注册表或日志行为；将 Skill 内容作为普通 Context background 输入，因此父课仍负责实际请求/响应日志、计划/工具过程日志和 final 来源验证。

## 通用流程日志

- 复用父课 `app/console.py`；Skill 选择请求和规划请求均使用同一 `ModelClient`，其实际 HTTP 请求体/返回体完整输出并遮盖凭据。
- 选择器在调用模型前记录当前阶段；ModelClient 输出实际待发 body。父课 PlanningAgent 继续输出规划上下文，工具注册表输出实际调用参数、结果或失败。
- Skill selector 拒绝无效选择后不加载包资源，不执行工具；不在流程结束后回放详细轨迹。

## 风险与决定

- frontmatter 只支持 JSON 对象语法这一 YAML 子集；格式错误显式失败，不尝试宽松解析。
- 初始目录发现必须只触及元数据；若扫描时读入 Skill 正文会破坏渐进加载的核心验收，因此以逐行读取至 frontmatter 终止符实现。
- 一个课程覆盖包契约、选择和渐进加载，但它们是同一 Skill 生命周期；不纳入市场、远程分发、脚本执行、复杂版本治理或多格式兼容。
- Skill 选择由 LLM 决定，但后续只接受本地发现目录中的名称；测试通过 mock 固定选择结果。

## 验证计划

- 针对性测试：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 启动检查：`bash -n run.sh`、`test -x run.sh`、缺少配置时确认退出码为 2 且未发起请求。
- 运行验证：通过 mock 的命令行交互确认 LLM 选择、selected-only 加载、父课工具调用与最终合并；独立运行 `./run.sh` 作为需要真实凭据的用户入口，不在实现验证中调用真实 API。
- 环境/差异检查：`git check-ignore .local/.env .venv/`、`git diff --check`。
