# 任务清单：lesson-07-agent-feedback

状态：已实现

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
- [x] 为 final 校验失败测试断言实时失败事件、反馈进入后续模型请求及修正后成功。
- [x] 增加 final 校验反复失败并耗尽修正额度的离线集成测试。
- [x] 按工具失败、final 校验修正、修正额度耗尽分类完善 README，并提供可执行复现命令。
- [x] 将固定响应演示改为场景专属 system 指令，并通过真实 ModelClient 运行 `/demo 1-3`。
- [x] 保留离线假模型测试作为确定性回归，并验证 CLI 为各场景传入正确引导。
- [x] 更新 README，说明场景使用真实 LLM、需要凭据且响应不保证遵循引导。

## 验证

- [x] Lesson 07：`PYTHONPATH=. .venv/bin/python -W error::SyntaxWarning -m unittest discover -s tests -q`，41 项通过。
- [x] Lesson 06 父课：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`，32 项通过。
- [x] `bash -n run.sh` 与 `test -x run.sh`：通过。
- [x] `git check-ignore lessons/lesson-07-agent-feedback/.venv .local/.env`：两项均被忽略。
- [x] 扫描 Lesson 07 Python 文件：无 Session、Memory、RAG、Workflow 或独立 Loop 导入。
- [x] `git diff --check`：通过。
- [x] final 场景：`PYTHONPATH=. .venv/bin/python -W error::SyntaxWarning -m unittest discover -s tests -p test_feedback.py -k final -v`，2 项通过并输出失败与修正流程。
- [x] 工具错误场景：`PYTHONPATH=. .venv/bin/python -W error::SyntaxWarning -m unittest discover -s tests -p test_feedback.py -k replans_after_tool_error -v`，1 项通过。
- [x] CLI 演示路由：`test_cli_runs_all_feedback_demos_through_model_client`，验证三个场景均经 ModelClient 并注入对应指令；网络响应由 mock 提供。
- [x] 场景指令单测：验证三个提示互不相同且拒绝非法场景号。
- [ ] 未执行真实模型 API 冒烟测试；运行时结果受模型响应影响，需本地有效凭据。