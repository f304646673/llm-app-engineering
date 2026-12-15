# 任务清单：lesson-04-short-term-memory

状态：已验证

## 规格与计划

- [x] 在 `spec.md` 中确认范围和验收标准。
- [x] 在 `plan.md` 中记录增量实现方案。

## 实现

- [x] 从 Lesson 03 复制独立快照并实现 Session 隔离的有限历史。
- [x] 更新主流程，让成功对话影响同一 Session 后续请求。
- [x] 添加离线单元与集成测试、README、设计说明和运行依赖文件。

## 验证

- [x] 运行本课离线单测和启动脚本语法检查。
- [x] 确认历史窗口、Session 隔离、失败处理和关闭清理。
- [x] 确认本地密钥与虚拟环境仍被 Git 忽略。

## 补充任务：统一流程日志

- [x] 继承并同步 `app/console.py`，在 ModelClient 边界展示由短期历史与当前输入组成的实际上下文及响应。
- [x] 集成测试比较日志上下文与 mock 请求，并验证真实事件顺序、TTY 颜色/flush、非 TTY 无 ANSI、无凭据。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`、`bash -n run.sh`、`test -x run.sh`、`git check-ignore ../../.local/.env .venv/probe`
- 结果：18 个测试通过；启动脚本语法有效且可执行；共享密钥路径和虚拟环境路径均被忽略。
- 追加流程日志验证：`PYTHONPATH=. /usr/bin/python3 -m unittest discover -s tests -q` 通过，20 项；`bash -n run.sh`、`test -x run.sh` 通过。