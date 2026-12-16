# 任务清单：lesson-03-function-calling

状态：已验证

## 规格与计划

- [x] 确认范围、工具调用数据契约与验收标准。
- [x] 记录从 Lesson 02 增量演进的实现计划。

## 实现

- [x] 从 Lesson 02 选择性继承配置、日志、上下文、模型和结构化输出。
- [x] 保留并接入单次工具调用协议、注册表和示例订单工具。
- [x] 移除 Session、Memory、RAG 模块及其专属测试。
- [x] 用离线测试覆盖直接 final、工具往返、协议拒绝和错误处理。
- [x] 更新 README 与 DESIGN_NOTES，突出 Tool Use 的最小增量。

## 验证

- [x] 运行本课与 Lesson 02 的离线回归测试。
- [x] 检查 `run.sh` 语法、可执行权限和单次入口行为。
- [x] 确认本地配置与虚拟环境仍被忽略。
- [x] 记录本课 README 的承接、当前目标、下一课缺口。

## 补充任务：统一流程日志

- [x] 继承 `app/console.py` 与 ModelClient 的实时上下文/响应日志。
- [x] 在 ToolRegistry 执行边界输出工具名、参数、结果或异常，不在入口重复记录。
- [x] 更新测试覆盖模型/工具事件顺序、TTY 颜色/flush、非 TTY 无 ANSI、凭据不泄露。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- 命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`、`bash -n run.sh`、`test -x run.sh`。
- 结果：22 项离线测试通过；启动脚本语法、可执行权限及仓库级 `.local/.env`、课程 `.venv/` 忽略规则检查通过。