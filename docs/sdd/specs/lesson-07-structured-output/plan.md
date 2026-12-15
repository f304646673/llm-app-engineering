# 实施计划：lesson-07-structured-output

## 起点

- 前一课快照：`lessons/lesson-06-rag-retrieval`。
- 必须保持的现有接口/模块：Session、两类 Memory、Retriever、ContextBuilder、ModelClient。

## 设计

- 新增模块：`app/output/parser.py`，定义响应数据对象、校验异常和 JSON 解析。
- 入口和用户流程：将固定 JSON 格式指令加入 Context；解析模型返回后展示字段，摘要进入短期历史。
- 数据流：检索/Memory context + JSON 输出约束 -> ModelClient 文本 -> parser -> CLI 与短期 Memory。
- 配置与依赖：标准库 `json`，无新增依赖。

## 增量演进

复制 Lesson 06 快照，新增 Output 模块，更新主流程提示与成功展示，并增加 parser / 集成测试和文档。不改 ModelClient 的协议边界。

## 风险与决定

- 采用严格字段集合，避免模型悄悄增加字段导致调用方误读。
- 不自动修复 Markdown fence 或不完整 JSON，失败直接呈现可诊断错误并保留会话可用性。

## 通用实时流程日志

- 沿用前课通用日志模块，在请求前显示包含 JSON 指令的最终上下文，在 parser 运行前显示原始模型文本。
- 测试记录的请求和响应与 ModelClient/parser 实际数据一致，并验证颜色、flush、非 TTY 纯文本和无凭据。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. python -m unittest discover -s tests -v`。
- 启动脚本/运行检查：`bash -n run.sh`，验证有效与无效输出流程。
- 如修改继承行为，需要执行的前序课程回归测试：Lesson 06 离线单测。