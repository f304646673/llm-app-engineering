# 实施计划：lesson-02-structured-output

## 起点

- 课程定位：核心主线 Lesson 02。
- `LESSONS.md` 中登记的唯一代码起点：`lessons/lesson-01-context-engineering`。
- 必须保持的接口/模块：`app/config.py`、`app/console.py`、`app/context/`、`app/model/`。
- 不引入 Session、Memory、RAG 或其他扩展课模块。

## 设计

- 新增模块：`app/output/parser.py`，定义响应数据对象、校验异常和 JSON 解析。
- 入口和用户流程：保留父课单次 CLI 请求，在 Context 指令中增加固定 JSON 格式要求；解析模型返回后展示字段。
- 数据流：父课 Context + JSON 输出约束 -> ModelClient 文本 -> parser -> CLI 展示。
- 配置与依赖：标准库 `json`，无新增依赖。

## 增量演进

从 Lesson 01 选择性延续 ModelClient、ContextBuilder、console 和配置；仅新增 Output 模块及最小 parser 集成。移除历史快照中的 Session、Memory、RAG 模块及其测试，不改 ModelClient 的协议边界。

## 风险与决定

- 采用严格字段集合，避免模型悄悄增加字段导致调用方误读。
- 不自动修复 Markdown fence 或不完整 JSON，失败直接呈现可诊断错误并保留会话可用性。

## 通用实时流程日志

- 沿用前课通用日志模块，在请求前显示包含 JSON 指令的最终上下文，在 parser 运行前显示原始模型文本。
- 测试记录的请求和响应与 ModelClient/parser 实际数据一致，并验证颜色、flush、非 TTY 纯文本和无凭据。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. python -m unittest discover -s tests -v`。
- 启动脚本/运行检查：`bash -n run.sh`，验证有效与无效输出流程。
- 如修改继承行为，需要执行的前序课程回归测试：Lesson 01 离线单测。