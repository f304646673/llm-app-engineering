# 实施计划：lesson-13-agent-feedback

## 起点

- 前一课快照：`lessons/lesson-12-agent-context-management`。
- 必须保持：计划与重规划、上下文压缩、工具轨迹、Session/Memory、Workflow 和原客服流程。

## 设计

- 新增 `app/feedback/`：工具错误反馈格式、最终响应检查器和修正上限异常。
- 扩展规划执行器：对可恢复工具异常反馈后继续决策；final 先检查再返回。
- CLI 显示反馈与修正次数，仅在最终检查通过后写入 Session；不重试模型网络异常。
- 在 AgentLoop 与 PlanningAgent 每次模型调用前按实际顺序逐条输出完整待发上下文，覆盖首次拼接及压缩、工具观察和反馈变化。
- 在 CLI、Agent loops 和工具注册表的实际决策边界同步输出解析、工具、反馈和结果阶段；TTY 使用洋红色 `[流程]` 并逐条 flush，非 TTY 保持纯文本。
- 不回放事后轨迹，不额外输出 API Key 或供应商传输封装；实际待发上下文按 role/content 展示。

## 增量演进

从 Lesson 12 复制独立快照。扩展规划执行器的决策状态和结果数据结构，新增反馈模块、测试、README 与设计说明。

## 风险与决定

- 当前检查器要求最终 `sources` 覆盖实际执行的工具名称；这是可离线验证的教学验收规则，不代表通用语义评估。
- 修正次数与模型总决策次数独立受限，避免无限循环；不可恢复异常直接抛出。
- 日志需便于观察教学流程，同时限制普通 INFO 输出；工具参数/结果与记忆内容只展示在本地运行日志中，不额外写入持久化。

## 验证计划

- `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- 覆盖首次及后续待发上下文内容/顺序、事件先于模型调用、失败反馈、计划修正、final 检查、Session 写入边界、TTY 颜色/flush，以及无敏感 payload/事后回放。
- `bash -n run.sh`、`test -x run.sh`；覆盖失败反馈、计划修正、final 检查和 Session 写入边界。