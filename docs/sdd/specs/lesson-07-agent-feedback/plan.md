# 实施计划：lesson-07-agent-feedback

## 起点

- 课程定位：核心主线 Lesson 07。
- `LESSONS.md` 中登记的唯一代码起点：`lessons/lesson-05-agent-planning`。
- 必须保持：计划与重规划、ContextBuilder、工具协议、结构化响应和实时日志。
- 不继承 Lesson 06 的 AgentContextManager、字符预算或压缩状态；Lesson 06 仅为相邻课程主题。
- 不携带 Session、Memory、RAG 或 Workflow；每条任务独立运行。

## 设计

- 新增 `app/feedback/`：工具错误反馈格式、最终响应检查器和修正上限异常。
- 从 Lesson 05 的规划执行器增量扩展：对可恢复工具异常反馈后继续决策；final 先检查再返回。
- 将 assistant 原响应、工具观察和 user feedback 直接追加到当前消息；通过独立的 `max_corrections` 与 `max_steps` 限制修正和总决策次数，不压缩消息。
- 单次任务入口显示反馈与修正次数，仅在最终检查通过后展示成功摘要；不重试模型网络异常。
- 以工具错误修正、final 来源校验修正和修正预算耗尽作为三个教学场景；离线假模型测试保证行为可重复。
- `/demo 1-3` 通过场景专属 system 指令引导真实 ModelClient 响应经正式 PlanningAgent；README 说明模型结果不确定。
- 每次模型调用前逐条输出实际待发上下文；在 PlanningAgent 和工具注册表边界同步输出解析、工具、反馈和结果阶段。
- TTY 使用洋红色 `[流程]` 并逐条 flush，非 TTY 保持纯文本；不回放事后轨迹或输出 API Key、供应商传输封装。

## 增量演进

从 Lesson 05 选择性延续独立快照。扩展规划执行器的决策状态和结果数据结构，新增反馈模块；不复制 Lesson 06 的上下文压缩实现，并省略 Session、Memory、RAG、Workflow 与无关自由 Loop 模块。

## 风险与决定

- 检查器要求 final 的 `sources` 覆盖实际执行的工具名称；这是可离线验证的教学规则，不代表通用语义评估。
- 修正次数与模型总决策次数独立受限；不可恢复异常直接失败。
- 消息历史随工具观察和反馈增长；本课用有界决策次数控制流程，不引入上下文预算管理。
- 工具参数和结果只用于本地实时流程输出，不写入持久化。

## 验证计划

- `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- 覆盖首个及后续待发上下文、事件先于模型调用、失败反馈、计划修正、final 检查、TTY 颜色/flush 和敏感数据边界。
- 覆盖 final 校验失败、修正成功和额度耗尽；验证三个 demo 指令调用 ModelClient 并传入不同场景指令。
- `bash -n run.sh`、`test -x run.sh`；运行 07、15、26 离线回归并检查谱系文档。