# 任务清单：lesson-17-tool-discovery

状态：已验证

## 规格与计划

- [x] 确认需求、非目标和验收标准。
- [x] 记录 Lesson 03 唯一父课与 Lesson 16 输入契约依赖。

## 实现

- [x] 建立 Lesson 03 独立快照并实现工具目录发现。
- [x] 将候选集连接到真实模型上下文和白名单执行接口。
- [x] 添加 README、DESIGN_NOTES 和离线测试。
- [x] 首次启动时自动准备虚拟环境，并为无依赖场景保留系统 Python 回退。

## 验证

- [x] 运行课程离线测试。
- [x] 检查不同任务候选及上下文差异。
- [x] 验证首次启动、脚本语法、可执行权限和忽略规则。
- [x] 记录验证结果。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`
- 结果：28 项继承及新增离线测试通过。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git check-ignore -v .local/.env .local/tool_catalog.json`、`git diff --check`
- 结果：启动脚本和忽略规则检查通过；本地凭据与运行数据均不提交。
- 行为：订单物流与退货政策任务进入不同候选上下文；不相关请求无工具候选；未注册工具被拒绝。
- 启动修复：隔离副本首次及重复运行 `./run.sh` 均自动处理虚拟环境并进入既有配置检查；无 API 请求。
- 测试：`.venv/bin/python -m unittest discover -s tests -v`，28 项通过。
- 检查：`bash -n run.sh`、`test -x run.sh`、`git check-ignore .venv`、`git diff --check` 均通过。