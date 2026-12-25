# 任务清单：lesson-07-agent-feedback

状态：已完成

## 规格与计划

- [x] 明确可恢复错误、final 来源检查、修正预算和验收标准。
- [x] 选择 Lesson 05 为唯一代码起点，并记录选择性继承范围；Lesson 06 仅为相邻课程主题。
- [x] 明确单次任务运行，不承接 Session、Memory、RAG 或 Workflow。

## 实现

- [x] 从 Lesson 05 选择性保留规划/重规划、ContextBuilder、模型、输出、工具和实时日志模块；不承接 AgentContextManager。
- [x] 在规划执行器中增加有界工具错误反馈和 final 来源修正。
- [x] 将入口精简为单次任务，只展示检查通过后的成功结果。
- [x] 删除 Session、Memory、RAG、Workflow、独立 Loop 代码及其旧流程测试。
- [x] 保留规划、ContextBuilder、工具、模型、输出和反馈离线测试。
- [x] 更新 README、DESIGN_NOTES 和单任务反馈集成测试。
- [x] 为 final 校验失败测试断言实时失败事件、反馈进入后续模型请求及修正后成功。
- [x] 增加 final 校验反复失败并耗尽修正额度的离线集成测试。
- [x] 按工具失败、final 校验修正、修正额度耗尽分类完善 README，并提供可执行复现命令。
- [x] 将固定响应演示改为场景专属 system 指令，并通过真实 ModelClient 运行 `/demo 1-3`。
- [x] 保留离线假模型测试作为确定性回归，并验证 CLI 为各场景传入正确引导。
- [x] 更新 README，说明场景使用真实 LLM、需要凭据且响应不保证遵循引导。

## 验证

- [x] Lesson 07 离线单测：36 项通过。
- [x] Lesson 15 离线单测：45 项通过。
- [x] Lesson 26 离线单测：41 项通过。
- [x] 三课启动脚本语法和可执行权限检查通过。
- [x] Lesson 07/15/26 源码不再包含 AgentContextManager、上下文预算或压缩器。
- [x] `.local/` 与课程 `.venv/` 仍被 Git 忽略。
- [x] SDD/Markdown 变更 `git diff --check` 通过。
- [x] 未运行真实模型 API 冒烟测试；运行时结果受模型响应影响，需本地有效凭据。