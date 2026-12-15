# 实施计划：lesson-11-agent-planning

## 起点

- 前一课快照：`lessons/lesson-10-workflow-state-machine`。
- 必须保持：原客服 Loop、退款 Workflow、Session/Memory/RAG、结构化响应和工具白名单。

## 设计

- 新增 `app/planning/`：计划/步骤数据结构、严格动作解析和有界计划执行器。
- CLI 新增 `/plan <task>`；模型返回计划时显示目标和步骤，执行首步后把工具结果作为观察，允许生成新计划。
- 扩展 `app/console.py`，在每次模型调用前按真实顺序逐条同步显示完整待发上下文消息；AgentLoop 与 PlanningAgent 实时显示解析动作、工具调用/结果及加入下一请求的观察。
- 流程输出使用 TTY 专属颜色并逐条 flush；移除 CLI 完成后的详细轨迹回放，不额外显示 API Key 或供应商传输封装，实际待发上下文按 role/content 展示。
- 最终响应继续使用 Lesson 07 的 `SupportResponse` 契约；仅最终摘要追加到 Session 历史。
- 标准库实现，不增加依赖。

## 增量演进

从 Lesson 10 复制为独立项目，只扩展规划模块、CLI、测试、README 与设计说明。另修正 Lesson 10 README 中下一课仍指向 Trace 的过期说明。

## 风险与决定

- 规划不等于 Workflow：开放任务由模型重规划，退款状态与规则仍由确定性代码控制。
- 每次计划只执行第一步，避免把计划直接当成可信批处理指令；决策步数有上限。

## 验证计划

- `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- 验证首轮/后续请求上下文内容和顺序、阶段事件先于模型调用、TTY 颜色与 flush，以及无旧式事后回放。
- `bash -n run.sh`、`test -x run.sh`；mock CLI 展示计划修订和最终结果。