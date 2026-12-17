# 任务清单：lesson-14-workflow-state-machine

状态：已验证

## 规格与计划

- [x] 将 Lesson 04 登记为唯一代码起点，记录选择性继承模块。
- [x] 将范围限定为单笔退款调查，不携带 Session、Memory 或 RAG。

## 实现

- [x] 保留 Lesson 04 的 AgentLoop、ToolRegistry、模型、结构化响应和实时日志。
- [x] 保留新增退款状态机、合法转移、订单事实门槛和确定性政策。
- [x] 将入口精简为单笔退款请求，展示状态轨迹、决定及原因。
- [x] 删除 Context、Session、Memory、RAG 和旧通用客服流程测试。
- [x] 更新 README、DESIGN_NOTES 和单次 Workflow 集成测试。
- [x] 为状态展示补充中文阶段含义，同时保留机器状态值。
- [x] 更新 README/DESIGN_NOTES 示例，并测试正常及非法转移日志的可读性。

## 验证

- [x] Lesson 14：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`，30 项通过。
- [x] Lesson 04 父课：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`，26 项通过。
- [x] `bash -n run.sh` 与 `test -x run.sh`：通过。
- [x] 离线覆盖批准/拒绝、非法状态转移、工具事实回退、Loop 上限及 CLI 状态轨迹。
- [x] 测试批准轨迹和非法转移日志同时呈现中文阶段含义及英文状态值。
- [x] Python 文件不再导入 Session、Memory、RAG 或其他 Lesson 源码。
- [x] `get_errors`：修改的 Python 文件未发现错误。
- [x] `git diff --check`：通过。