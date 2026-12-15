# 实施计划：lesson-04-short-term-memory

## 起点

- 前一课快照：`lessons/lesson-03-session`。
- 必须保持的现有接口/模块：SessionStore、ContextBuilder.build_messages、ModelClient.complete。

## 设计

- 新增模块：`app/memory/short_term.py`，以 Session ID 为键保存角色消息并提供最近 N 轮。
- 入口和用户流程：在选中 Session 中调用模型；成功后追加完整轮次；切换和关闭 Session 时体现隔离与清理。
- 数据流：历史消息 + system context + 当前输入 -> ModelClient -> 成功回答 -> 追加一轮。
- 配置与依赖：标准库，无新增配置依赖；最近轮数使用小型常量。

## 增量演进

从 Lesson 03 复制 `app/`、测试与运行骨架，新增 Memory 模块并调整 `main.py`、README 和设计说明。继承代码只在入口组合历史；不改 Session 和模型协议。

## 风险与决定

- 仅在成功回答后原子追加一轮，避免模型异常留下悬空 user 消息。
- 内存存储随进程结束而清空，符合本课短期范围。

## 通用实时流程日志

- 沿用继承的 `app/console.py` 和 ModelClient 边界，输出短期历史与当前输入组成的最终消息。
- 集成测试比较日志上下文与 mock ModelClient 收到的消息，并验证响应/TTY/非 TTY/flush/凭据契约。

## 验证计划

- 针对性测试命令：`PYTHONPATH=. python -m unittest discover -s tests -v`。
- 启动脚本/运行检查：`bash -n run.sh`，检查可执行位与交互流程。
- 如修改继承行为，需要执行的前序课程回归测试：Lesson 03 离线单测。