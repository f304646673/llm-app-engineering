# 任务清单：lesson-07-structured-output

状态：已验证

## 规格与计划

- [x] 在 `spec.md` 中确认范围和验收标准。
- [x] 在 `plan.md` 中记录增量实现方案。

## 实现

- [x] 从 Lesson 06 复制独立快照并实现严格 JSON 输出解析器。
- [x] 把结构化响应、用户展示和有效摘要记忆接入完整流程。
- [x] 添加 parser 和离线集成测试、README 与设计说明。

## 验证

- [x] 运行本课离线测试及启动脚本语法检查。
- [x] 验证 schema 错误拒绝、有效输出和失败时不写历史。
- [x] 确认虚拟环境和本地配置保持忽略。

## 补充任务：统一流程日志

- [x] 继承并同步 `app/console.py`，在 ModelClient 边界展示最终结构化输出约束上下文和原始模型文本。
- [x] 测试日志请求与 parser 输入实际一致，并验证顺序、TTY 颜色/flush、非 TTY 无 ANSI、无凭据。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- 命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`、`bash -n run.sh`、`test -x run.sh`、`git check-ignore ../../.local/.env .local/long_term_memory.json .venv/probe`
- 结果：30 个测试通过；启动脚本语法有效且可执行；共享密钥、长期事实数据和虚拟环境路径均被忽略。
- 追加流程日志验证：`PYTHONPATH=. /usr/bin/python3 -m unittest discover -s tests -q` 通过，32 项；`bash -n run.sh`、`test -x run.sh` 通过。