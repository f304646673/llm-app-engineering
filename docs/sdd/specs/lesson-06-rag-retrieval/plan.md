# 实施计划：lesson-06-rag-retrieval

## 起点

- 前一课快照：`lessons/lesson-05-long-term-memory`。
- 必须保持的现有接口/模块：Session、短期与长期 Memory、ContextBuilder、ModelClient。

## 设计

- 新增模块：`app/retrieval/search.py` 和小型 `knowledge_base.json` 示例语料。
- 入口和用户流程：每次普通问题先检索，显示来源，再与用户 Memory、短期历史组合后请求模型。
- 数据流：query -> top-k 文档片段 -> 有来源的 Context -> ModelClient -> 文本回答。
- 配置与依赖：标准库 JSON、正则和路径，无新增依赖。

## 增量演进

复制 Lesson 05 快照，新增 Retrieval 模块和示例知识库；只改入口组合检索结果，并补充测试和课程文档。

## 风险与决定

- 关键词检索仅适合教学用小语料，明确其词面匹配局限。
- 平分结果按来源标识排序，确保测试和演示可重复。

## 通用实时流程日志

- 沿用前课通用日志模块，在 ModelClient 边界显示检索来源/片段与其他 context 合并后的最终消息及返回文本。
- 测试日志中的 context 与实际请求一致，并检查调用顺序、TTY/非 TTY、flush 和凭据约束。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. python -m unittest discover -s tests -v`。
- 启动脚本/运行检查：`bash -n run.sh`，确认示例查询展示实际来源。
- 如修改继承行为，需要执行的前序课程回归测试：Lesson 05 离线单测。