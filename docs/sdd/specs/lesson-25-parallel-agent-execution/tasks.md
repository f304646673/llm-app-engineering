# 任务清单：lesson-25-parallel-agent-execution

状态：已验证

## 规格与计划

- [x] 在 `spec.md` 中确认范围和验收标准。
- [x] 在 `plan.md` 中记录增量实现方案。
- [x] 确认 `LESSONS.md` 中恰好登记唯一父课 Lesson 23。

## 实现

- [x] 从 Lesson 23 选择性复制独立运行所需模块。
- [x] 实现有界 ready-set 并发、依赖 barrier 和稳定 fan-in。
- [x] 增加只读政策查询 Worker 作为独立任务场景。
- [x] 添加离线并发、依赖、失败隔离和稳定排序测试。
- [x] 验证模型/工具日志契约与凭据脱敏。
- [x] 捕获 `urlopen` 的直接读取超时并转换为明确的 `ModelAPIError`。
- [x] 添加离线超时回归测试，确认不泄露凭据、不产生 traceback。
- [x] 添加入口、前台启动脚本、README、DESIGN_NOTES 和 requirements。

## 验证

- [x] 在本课环境中运行单测（当前环境无 venv 支持，使用 system Python）。
- [x] 验证 `--demo`、启动脚本语法/权限和进程退出行为。
- [x] 运行 Lesson 23 父课回归。
- [x] 确认本地密钥与虚拟环境仍被 Git 忽略。
- [x] 在下方记录本次修复的实际命令和结果。

## 验证记录

- 命令：`python3 -m unittest discover -s tests -v`（本课）；`./run.sh --demo`；`bash -n run.sh`；`python3 -m unittest discover -s tests -v`（Lesson 23）；根目录 `git check-ignore -v .local/.env lessons/lesson-25-parallel-agent-execution/.venv/bin/python` 与 `git diff --check`。
- 复现：`printf '%s\\n' 'Find order status and return policy for ORD-1001' | ./run.sh`，模型服务读取响应超时并抛出未捕获 `TimeoutError`。
- Lesson 25：`.venv/bin/python -m unittest discover -s tests -v`，22 项通过；包含客户端超时和入口无 traceback 测试。
- Lesson 23 父课：`.venv/bin/python -m unittest discover -s tests -v`，19 项通过。
- 离线流程：`./run.sh --demo` 三个场景均完成。
- 启动和忽略规则：`bash -n run.sh`、可执行权限及 `.local/.env`/`.venv/` 忽略检查均通过。
- 实际模型请求仍在配置服务的 60 秒读取窗口内超时；未重复发起真实请求。修复后该异常由入口以 `Model request failed` 处理，不再输出 traceback。
