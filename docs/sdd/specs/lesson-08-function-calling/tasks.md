# 任务清单：lesson-08-function-calling

状态：已实现（本课虚拟环境的解释器段错误待处理）

## 规格与计划

- [x] 确认范围、工具调用数据契约与验收标准。
- [x] 记录从 Lesson 07 增量演进的实现计划。

## 实现

- [x] 从 Lesson 07 复制独立快照并增加单次工具调用协议、注册表和示例工具。
- [x] 将工具请求、一次执行、结果回传和结构化最终答复接入完整客服流程。
- [x] 添加离线 parser、dispatcher、集成测试及课程 README、DESIGN_NOTES。

## 验证

- [x] 使用系统 Python 回退运行离线单测；本课 `.venv/` 解释器在 JSON 损坏输入用例段错误，已记录。
- [x] 检查 `run.sh` 语法、可执行权限和启动/退出行为。
- [x] 确认本地配置与虚拟环境仍被忽略。
- [x] 记录本课 README 的承接、当前目标、下一课缺口。

## 补充任务：统一流程日志

- [x] 继承并同步 `app/console.py` 与 ModelClient 的实时上下文/响应日志。
- [x] 在 ToolRegistry 执行边界输出工具名、参数、结果或异常，不在入口重复记录。
- [x] 更新测试覆盖模型/工具事件顺序、TTY 颜色/flush、非 TTY 无 ANSI、凭据不泄露。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- 命令：`PYTHONPATH=. /usr/bin/python3.12 -m unittest discover -s tests -v`
- 结果：37 项通过；本课 `.venv/bin/python` 运行相同测试时在标准库 `json` 解析 `{broken` 处段错误。`bash -n run.sh`、`run.sh` 启动后 `/quit`、`git check-ignore` 均通过。
- 追加流程日志验证：`PYTHONPATH=. /usr/bin/python3 -m unittest discover -s tests -q` 通过，40 项；`bash -n run.sh`、`test -x run.sh` 通过。