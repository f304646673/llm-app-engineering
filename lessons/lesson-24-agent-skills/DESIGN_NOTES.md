# Lesson 24 设计说明

## 相较唯一代码起点的增量

唯一代码父课为 Lesson 04。选择性承接其 `Settings`、`ModelClient`、`ContextBuilder`、实时流程日志、有界 `AgentLoop`、结构化响应和示例订单/配送工具。新增 Skill 包契约、目录发现、模型选择、按需加载正文/引用，并将所选内容加入父课循环的初始 Context。Skill 包是本课唯一新增主题；不引入显式计划协议、跨任务经验或额外来源门槛。

新增 `app/skills/catalog.py` 和 `app/skills/selector.py`。前者把本地 Skill 包分为轻量元数据描述与按需加载后的正文/参考资料；后者将任务和轻量目录提交给模型，只接受目录内名称或 `null`。`main.py` 将被选中的 Skill 渲染成 Context，再交给父课工具循环。

## Skill 包数据契约

每个直接子目录是一项 Skill，入口名为 `SKILL.md`。frontmatter 以 `---` 分隔，内部是 JSON 对象（YAML 语法子集），仅支持：

- `name`：小写连字符名称，必须与包目录名相同。
- `description`：非空用途描述，供发现/选择阶段使用。
- `references`：可选的相对 Markdown 路径列表，只在 Skill 被选中后加载。

发现阶段按名称排序并逐行读取到 frontmatter 结束，不把正文或引用资料读入描述对象。加载阶段重读所选包以检测元数据是否变化，读取非空正文及引用列表中的文件。引用必须是相对 POSIX Markdown 路径，不能包含 `.`/`..` 路径段；解析符号链接后也必须留在包目录中。未选中的包只要求其 frontmatter 有效，引用文件不会提前打开。

模型选择协议为仅含 `skill` 字段的 JSON 对象，值是目录中的精确名称或 `null`。额外字段、未知名称、空名称、错误 JSON 均终止任务，不加载 Skill、不执行工具。

## 运行时数据流

1. `SkillCatalog.discover()` 暴露轻量名称、描述和引用名。
2. `SkillSelector` 将任务与名称/描述发送给 `ModelClient`。
3. 只有名称匹配的选择才调用 `SkillCatalog.load()` 读取完整 Skill 内容。
4. `render_skill()` 将说明与引用资料加入现有工具背景，`ContextBuilder` 构造循环的初始消息。
5. Lesson 04 的 `AgentLoop` 解析 `tool_call` 或 `final`；每轮最多执行一个工具，实际观察进入下一轮消息，最终响应只按既有结构化输出契约解析。

如果模型选择 `null`，不加载包内容，仍由父课有界工具循环完成任务。未选择时 Skill 正文和引用不会进入 context。

## 模型供应商协议边界

Skill catalog 和 selector 只依赖内部 descriptor、task 和选择 JSON，不包含供应商协议字段。选择和工具循环共享同一个继承的 `ModelClient`，由其完整记录实际请求/响应 body 并遮盖 API Key。`app/console.py` 继续提供 TTY 颜色、flush 和非 TTY 纯文本；工具调用/结果沿父课循环及注册表边界实时输出，不自动重试失败步骤。

## 验证与局限

离线测试 mock `ModelClient`，确认首个选择请求无正文/引用，后续循环请求只包含被选 Skill；集成测试使用本地订单和配送工具验证订单观察进入后续请求、tracking number 使用真实观察，并覆盖循环上限。模型动作或工具错误直接终止，不触发自动修正重试。

发现只支持本地即时子目录和 JSON frontmatter 子集；选择质量依赖模型描述匹配。当前不加载未声明资源、不执行脚本、不组合多个 Skill，也没有远程分发或版本管理。未来若支持任意 YAML 或更广泛的 Skill 兼容格式，应单独评估依赖和规格，不在本课隐式扩大。
