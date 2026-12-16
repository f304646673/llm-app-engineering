# 任务清单：仓库级 LLM 配置引导

状态：待实现

## 规格与计划

- [x] 确认仓库级问题、范围和验收标准。
- [x] 记录模板、根 README 与启动预检的实施方案。

## 实现

- [x] 新增无凭据的根目录 `.env.example`。
- [x] 新增根目录 README，写明配置、课程启动、离线测试和密钥处理方式。
- [x] 为所有已实现课程启动脚本增加安全的缺配置提示。

## 验证

- [x] 检查所有已实现 `run.sh` 的 Bash 语法。
- [x] 隔离验证缺配置提示，不接触仓库真实密钥。
- [x] 确认 `.local/` 仍被忽略且 `.env.example` 可跟踪。
- [x] `git diff --check`。

## 验证记录

- 命令：`find lessons -name run.sh -print0 | xargs -0 -n1 bash -n`
- 结果：13 个启动脚本语法检查通过。
- 命令：在临时仓库结构中以隔离环境运行脚本，分别验证两个必需变量都缺失、各自单独缺失、以及通过环境变量提供两项配置。
- 结果：缺配置时退出码为 2 并提示对应变量及 `.env.example`；外部变量齐全时正常进入 Python 进程；未读取或打印真实密钥。
- 命令：`git check-ignore -v .local/.env`，并确认 `git check-ignore -q .env.example` 返回非零；`git diff --check`
- 结果：`.local/.env` 被 `.gitignore` 忽略，模板可跟踪，差异格式检查通过。