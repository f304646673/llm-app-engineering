# 任务清单：课程启动脚本环境准备

状态：已实现

## 规格与计划

- [x] 在 `spec.md` 中确认范围和验收标准。
- [x] 在 `plan.md` 中记录实现方案和验证方式。

## 实现

- [x] 更新 Lesson 05–13 启动脚本，支持首次环境准备和依赖检测。
- [x] 保留无依赖课程在 venv 不可用时的明确警告回退；有依赖时失败并提示。
- [x] 更新 SDD 宪章、流程、项目成功标准、README 模板和三课运行说明。
- [x] 脚本不自动删除 `.venv`，仍以前台 `exec` 启动主程序。

## 验证

- [x] 三课 `run.sh` 均通过 `bash -n` 和可执行权限检查。
- [x] 三课 CLI 冒烟测试均进入会话并响应 `/quit`。
- [x] Lesson 05–13 离线单测分别通过 55、60、66 项。
- [ ] 在具备 venv 支持的干净环境验证自动创建及依赖安装分支。
- [ ] 在无 venv 支持且依赖非空的环境验证明确失败分支。

## 验证记录

- 命令：每课目录执行 `bash -n run.sh`、`test -x run.sh`、`printf 'smoke-user\\n/quit\\n' | env LLM_API_KEY=test-key LLM_MODEL=test-model ./run.sh` 和 `PYTHONPATH=. python3 -m unittest discover -s tests -v`。
- 结果：三个 CLI 冒烟测试成功；单测分别为 55、60、66 项，全部通过。当前机器缺少 Python venv 支持，脚本按无依赖回退路径使用系统 Python；venv 创建及非空依赖失败分支未验证。
