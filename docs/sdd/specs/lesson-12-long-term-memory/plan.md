# 实施计划：lesson-12-long-term-memory

## 起点

- 前一课快照：`lessons/lesson-11-short-term-memory`。
- 必须保持的现有接口/模块：SessionStore、MemoryStore 短期历史、ContextBuilder、ModelClient。

## 设计

- 新增模块：`app/memory/long_term.py`，使用 JSON 文件按 user_id 保存显式事实。
- 入口和用户流程：增加 `/remember`、`/memory`、`/forget` 命令；普通问题继续经过 Session 历史和模型。
- 数据流：用户事实 -> LongTermMemoryStore -> 当前用户的 system context；短期消息仍按 Session ID 存储。
- 配置与依赖：标准库；默认文件位于课程 `.local/`，测试注入临时路径。

## 增量演进

复制 Lesson 11 快照，新增长期 Memory 模块并更新入口、测试和文档。短期 Memory 不落盘；只改入口以组合长期事实。

## 风险与决定

- 写入使用临时文件替换，避免进程中断留下半截 JSON。
- 对无效 JSON 抛出领域异常，禁止将损坏文件当空数据覆盖。

## 通用实时流程日志

- 沿用前课通用日志模块，在 ModelClient 边界显示当前用户长期事实与会话上下文组成的最终消息。
- 测试确认日志和实际请求都只包含当前用户数据，并满足响应顺序、TTY/非 TTY、flush 与凭据约束。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. python -m unittest discover -s tests -v`。
- 启动脚本/运行检查：`bash -n run.sh`，检查默认路径不进入 Git。
- 如修改继承行为，需要执行的前序课程回归测试：Lesson 11 离线单测。