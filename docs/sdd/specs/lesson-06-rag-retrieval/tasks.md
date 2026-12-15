# 任务清单：lesson-06-rag-retrieval

状态：已验证

## 规格与计划

- [x] 在 `spec.md` 中确认范围和验收标准。
- [x] 在 `plan.md` 中记录增量实现方案。

## 实现

- [x] 从 Lesson 05 复制快照，增加本地关键词检索及示例语料。
- [x] 把检索 context 与来源展示接入完整客服流程。
- [x] 添加检索和集成离线测试、README 与设计说明。

## 验证

- [x] 运行本课离线测试与启动脚本语法检查。
- [x] 验证 top-k、稳定排序、无匹配和来源注入。
- [x] 确认虚拟环境与本地用户数据保持忽略。

## 补充任务：统一流程日志

- [x] 继承并同步 `app/console.py`，在 ModelClient 边界展示实际检索片段/来源、记忆、历史和当前输入的组合及响应。
- [x] 集成测试比较展示上下文与 ModelClient 收到的消息，并验证顺序、TTY 颜色/flush、非 TTY 无 ANSI、无凭据。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`、`bash -n run.sh`、`test -x run.sh`、`git check-ignore ../../.local/.env .local/long_term_memory.json .venv/probe`
- 结果：26 个测试通过；启动脚本语法有效且可执行；共享密钥、长期事实数据和虚拟环境路径均被忽略。
- 追加流程日志验证：`PYTHONPATH=. /usr/bin/python3 -m unittest discover -s tests -q` 通过，28 项；`bash -n run.sh`、`test -x run.sh` 通过。