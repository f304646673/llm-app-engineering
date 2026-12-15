# 任务清单：lesson-13-agent-feedback

状态：已验证

## 规格与计划

- [x] 明确可恢复错误、响应检查、修正预算和验收标准。
- [x] 记录从 Lesson 12 增量复制的实现计划。

## 实现

- [x] 创建独立 Lesson 13 快照和反馈/结果检查模块。
- [x] 扩展规划执行器以处理有界反馈与修正。
- [x] 添加工具失败恢复、final 检查、耗尽预算及 CLI 集成测试。
- [x] 编写 README 与 DESIGN_NOTES。
- [x] 为上下文构造、记忆读取、LLM 动作解析与工具调用补充可读的实时阶段输出。
- [x] 在每次模型调用前逐条显示实际待发上下文消息及其拼接顺序，覆盖首轮和后续轮。
- [x] 验证阶段输出即时有序、TTY 专属颜色和 flush 正常，且不回放轨迹、不额外输出 API Key 或供应商传输封装。
- [x] 更新离线日志断言和运行文档，说明阶段输出的观察内容。
- [x] 更新 README 日志说明，区分实时上下文 stdout 与 DEBUG 传输 payload。

## 验证

- [x] 运行本课完整离线单测。
- [x] 检查启动脚本语法、可执行权限和 Git 忽略规则。
- [x] 记录本课验证命令与结果。
- [x] 验证日志包含完整待发上下文及关键流程值，且未额外转储 API Key 或供应商传输封装。

## 验证记录

- `PYTHONPATH=. python3 -m unittest discover -s tests -q`：68 项通过。
- Lesson 12 回归：同一命令，61 项通过。
- Lesson 11–13 的 `bash -n run.sh` 与 `test -x run.sh`：通过。
- `printf 'smoke-user\n/quit\n' | env LLM_API_KEY=test-key LLM_MODEL=test-model ./run.sh`：本课正常启动并退出。
- `git check-ignore` 检查三课 `.venv/` 路径和 `.local/.env`：均被忽略。
- 结果：首轮和后续请求的完整上下文在每次模型调用前实时逐条输出；计划、工具和反馈事件按发生顺序展示，TTY 色彩与 flush 测试通过。容器缺少 `python3-venv`/`ensurepip`，按规则使用系统 Python。