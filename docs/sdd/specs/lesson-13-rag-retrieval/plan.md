# 实施计划：lesson-13-rag-retrieval

## 起点

- 课程定位：扩展课程 Lesson 13。
- `LESSONS.md` 中登记的唯一代码起点：`lessons/lesson-01-context-engineering`。
- 选择性继承配置、ContextBuilder、ModelClient、console 与对应测试；不复制 Session 或 Memory 模块。

## 设计

- 新增模块：`app/retrieval/search.py` 和小型 `knowledge_base.json` 示例语料。
- 入口和用户流程：接收一条问题，先检索并显示来源，再将检索片段组合进当前 Context 请求模型。
- 数据流：单次 query -> top-k 文档片段 -> 有来源的 Context -> ModelClient -> 文本回答。
- 在 `KeywordRetriever.search()` 的实际检索/排序边界输出查询词、匹配候选分数、确定性排序、top-k 取舍和命中文本；由入口传入 API key 供既有 console 凭据遮盖。
- 配置与依赖：标准库 JSON、正则和路径，无新增依赖。

## 增量演进

从 Lesson 01 选择性延续独立快照，新增 Retrieval 模块和示例知识库；入口只组合当前查询和检索结果，并补充测试和课程文档。

## 风险与决定

- 关键词检索仅适合教学用小语料，明确其词面匹配局限。
- 平分结果按来源标识排序，确保测试和演示可重复。

## 通用实时流程日志

- 沿用 Lesson 01 通用日志模块，在 ModelClient 边界显示检索来源/片段与当前任务 context 合并后的最终消息及返回文本。
- 测试日志中的 context 与实际请求一致，并检查调用顺序、TTY/非 TTY、flush 和凭据约束。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. python -m unittest discover -s tests -v`。
- 验证检索日志与真实结果一致，且查询、排序、top-k 选择事件均先于实际模型请求；覆盖无匹配场景。
- 验证结果：Lesson 13 离线单测 18 项通过；日志顺序/内容、无匹配、API key 脱敏集成测试通过；`get_errors` 与 `git diff --check` 通过。
- 启动脚本/运行检查：`bash -n run.sh`，确认示例查询展示实际来源。
- 如修改继承行为，需要执行的父课回归测试：Lesson 01 离线单测。