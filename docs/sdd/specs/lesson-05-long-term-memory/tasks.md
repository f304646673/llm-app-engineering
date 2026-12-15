# 任务清单：lesson-05-long-term-memory

状态：已验证

## 规格与计划

- [x] 在 `spec.md` 中确认范围和验收标准。
- [x] 在 `plan.md` 中记录增量实现方案。

## 实现

- [x] 从 Lesson 04 复制快照并增加显式、持久化的用户事实存储。
- [x] 把记忆管理命令和当前用户事实注入组合进主流程。
- [x] 添加临时文件离线测试、README、设计说明和运行依赖文件。

## 验证

- [x] 运行本课单测与启动脚本语法检查。
- [x] 确认跨 Session 持久化、跨用户隔离、删除和损坏文件处理。
- [x] 确认本地数据与虚拟环境仍被 Git 忽略。

## 补充任务：统一流程日志

- [x] 继承并同步 `app/console.py`，在 ModelClient 边界展示当前用户长期事实与会话上下文组成的实际请求和响应。
- [x] 测试日志与请求均不包含其他 user_id 的事实，并验证顺序、TTY 颜色/flush、非 TTY 无 ANSI、无凭据。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`、`bash -n run.sh`、`test -x run.sh`、`git check-ignore ../../.local/.env .local/long_term_memory.json .venv/probe`
- 结果：22 个测试通过；启动脚本语法有效且可执行；共享密钥、长期事实数据和虚拟环境路径均被忽略。
- 追加流程日志验证：`PYTHONPATH=. /usr/bin/python3 -m unittest discover -s tests -q` 通过，24 项；`bash -n run.sh`、`test -x run.sh` 通过。