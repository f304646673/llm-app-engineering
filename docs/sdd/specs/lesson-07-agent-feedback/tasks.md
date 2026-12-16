# 任务清单：lesson-07-agent-feedback

状态：已验证

## 规格与计划

- [x] 明确可恢复错误、final 来源检查、修正预算和验收标准。
- [x] 选择 Lesson 06 为唯一代码起点，并记录选择性继承范围。
- [x] 明确单次任务运行，不承接 Session、Memory、RAG 或 Workflow。

## 实现

- [x] 保留规划/重规划、AgentContextManager、ContextBuilder、模型、输出、工具和实时日志模块。
- [x] 在规划执行器中增加有界工具错误反馈和 final 来源修正。
- [x] 将入口精简为单次任务，只展示检查通过后的成功结果。
- [x] 删除 Session、Memory、RAG、Workflow、独立 Loop 代码及其旧流程测试。
- [x] 保留规划、上下文、工具、模型、输出和反馈离线测试。
- [x] 更新 README、DESIGN_NOTES 和单任务反馈集成测试。

## 验证

- [x] Lesson 07：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`，35 项通过。
- [x] Lesson 06 父课：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`，32 项通过。
- [x] `bash -n run.sh` 与 `test -x run.sh`：通过。
- [x] `git check-ignore lessons/lesson-07-agent-feedback/.venv .local/.env`：两项均被忽略。
- [x] 扫描 Lesson 07 Python 文件：无 Session、Memory、RAG、Workflow 或独立 Loop 导入。
- [x] `git diff --check`：通过。