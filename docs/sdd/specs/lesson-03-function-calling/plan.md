# 实施计划：lesson-03-function-calling

## 起点

- 课程定位：核心主线 Lesson 03（Tool Use）。
- `LESSONS.md` 中登记的唯一代码起点：`lessons/lesson-02-structured-output`。
- 必须保持的接口/模块：config、console、ContextBuilder、ModelClient、SupportResponse parser。
- 只新增 tools 协议/注册表/单次执行器；不引入 Session、Memory 或 Retriever。

## 设计

- 新增模块：`app/tools/`，包含工具请求协议、工具注册表和本地订单查询函数。
- 入口和用户流程：模型可直接返回 final，或提出一个工具请求；应用校验并执行一次；工具结果回传模型；最终 JSON 经 Lesson 02 parser 校验后展示。
- 数据流：用户输入 + 前课上下文 -> ModelClient -> ToolCallRequest -> allowlisted tool -> tool result -> ModelClient -> SupportResponse。
- 配置与依赖：标准库，无新增依赖；订单记录为本地 fixture。

## 增量演进

从 Lesson 02 选择性延续 app、tests、启动配置和文档中仍相关的部分。新增 tools 模块并改入口以编排零次或一次工具调用；移除历史快照中的 Session、Memory、RAG 模块及其专属测试，不实现循环。

## 风险与决定

- 模型输出是非可信请求，只按工具名和参数 schema 分发，不执行生成代码。
- 一次调用上限用于清晰呈现请求、执行、回传三个边界；多步行为留给 Lesson 04。

## 通用实时流程日志

- 沿用 `app/console.py` 与 ModelClient 边界；在 ToolRegistry 执行边界输出工具名、参数、结果或异常。
- 测试首轮上下文、工具事件及后续请求的真实发生顺序，并覆盖 TTY/非 TTY、flush 和凭据脱敏。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`。
- 启动脚本/运行检查：`bash -n run.sh`，并检查前台输入输出和退出状态。
- 如修改继承行为，需要执行的前序课程回归测试：Lesson 02 离线单测。