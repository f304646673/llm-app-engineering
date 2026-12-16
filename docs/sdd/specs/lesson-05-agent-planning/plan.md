# 实施计划：lesson-05-agent-planning

## 起点

- 课程定位：核心主线 Lesson 05。
- `LESSONS.md` 中登记的唯一代码起点：`lessons/lesson-04-loop-engineering`。
- 选择性继承：ContextBuilder、ModelClient、Output parser、console、ToolRegistry 和工具协议。
- 不携带 Session、Memory、RAG 或 Workflow。

## 设计

- 新增 `app/planning/`：计划/步骤数据结构、严格动作解析和有界计划执行器。
- 单次任务入口接收任务文本；模型返回计划时显示目标和步骤，执行首步后把工具结果作为观察，允许生成新计划。
- 扩展 `app/console.py`，在每次模型调用前按真实顺序逐条同步显示完整待发上下文消息；AgentLoop 与 PlanningAgent 实时显示解析动作、工具调用/结果及加入下一请求的观察。
- 流程输出使用 TTY 专属颜色并逐条 flush；移除 CLI 完成后的详细轨迹回放，不额外显示 API Key 或供应商传输封装，实际待发上下文按 role/content 展示。
- 最终响应继续使用父课携带的 `SupportResponse` 契约；不写入跨轮历史。
- 标准库实现，不增加依赖。

## 增量演进

从 Lesson 04 选择性延续为独立项目；新增规划协议和规划执行器，以模型计划替代自由工具动作作为下一步决策格式，并移除 Session、Memory、RAG 与 Workflow。

## 风险与决定

- 规划不等于 Workflow：开放任务由模型重规划，退款状态与规则仍由确定性代码控制。
- 每次计划只执行第一步，避免把计划直接当成可信批处理指令；决策步数有上限。

## 验证计划

- `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- 验证首轮/后续请求上下文内容和顺序、阶段事件先于模型调用、TTY 颜色与 flush，以及无旧式事后回放。
- `bash -n run.sh`、`test -x run.sh`；mock 单次入口展示计划修订和最终结果，并回归 Lesson 04。