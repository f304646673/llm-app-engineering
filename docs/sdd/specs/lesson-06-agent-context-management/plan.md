# 实施计划：lesson-06-agent-context-management

## 起点

- 课程定位：核心主线 Lesson 06。
- `LESSONS.md` 中登记的唯一代码起点：`lessons/lesson-05-agent-planning`。
- 必须保持：有界计划/重规划、工具协议、上下文与模型接口、结构化响应和实时日志。
- 不携带 Session、Memory、RAG 或 Workflow；每条任务独立运行。

## 设计

- 新增 `app/context/agent_context.py`：按字符预算决定保留完整轨迹或生成结构化压缩消息。
- PlanningAgent 在每次模型决策前调用管理器，执行状态包括目标、当前计划和已验证工具结果。
- PlanningAgent 暴露经校验的运行时预算更新接口；轻量 CLI 循环通过 `/context-budget [正整数]` 查询或调整预算，设置立即作用于后续独立任务，启动环境变量只提供初始值。
- 在 AgentLoop 与 PlanningAgent 的模型调用边界逐条同步展示实际待发消息及顺序；覆盖首轮基础拼接和后续压缩、工具观察加入后的上下文。
- 计划、工具及上下文阶段事件在发生时输出，使用 TTY 专属颜色并逐条 flush，不在 CLI 结束时回放详细轨迹；不额外输出凭据或供应商传输封装。
- 结果记录压缩次数及压缩前后字符数，CLI 展示可观察差异；无新增依赖。

## 增量演进

从 Lesson 05 选择性延续独立快照；新增上下文管理模块并在规划执行器中接入预算策略，保留预算设置命令所需的轻量 CLI 循环，移除与本课无关的 Session、Memory、RAG 和 Workflow。

## 风险与决定

- 使用字符预算以便离线精确测试；文档说明其不是模型 tokenizer。
- 只压缩可由结构化执行状态重建的历史；必要事实仍超预算时显式失败，禁止静默裁剪。

## 验证计划

- `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- 覆盖预算更新接口、CLI 查询/更新/非法输入，并确认后续规划使用新预算。
- 验证首次与后续实际待发上下文的消息内容/顺序、同步事件先于模型调用、TTY 颜色/flush、压缩状态保留及无事后轨迹回放。
- `bash -n run.sh`、`test -x run.sh`；验证压缩保留状态并回归 Lesson 05 的计划流程。