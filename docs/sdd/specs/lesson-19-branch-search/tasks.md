# 任务清单：lesson-19-branch-search

状态：已验证

## 规格与计划

- [x] 确认需求、非目标和验收标准。
- [x] 评估 Lesson 05 为唯一父课的适配性及其相对 Lesson 04 的优势。
- [x] 明确模型排序与确定性搜索/验收的职责边界。

## 实现

- [x] 建立 Lesson 05 独立快照。
- [x] 实现严格校验的 LLM 合法分支排序协议。
- [x] 将模型排序连接到有预算的分支搜索、状态快照和回退。
- [x] 连接确定性 goal checker 与真实 LLM CLI，并保留无密钥 demo。
- [x] 更新 README、设计说明和 mock LLM 离线测试。

## 验证

- [x] 运行课程离线测试并验证模型排序、回退和预算边界。
- [x] 验证默认模型配置处理及离线 demo。
- [x] 检查启动脚本、忽略规则和课程文档。
- [x] 记录确切命令和结果。

## 验证记录

## 验证记录

- 命令：`PYTHONPATH=. python3 -m unittest discover -s tests -v`
- 结果：34 项离线测试通过；mock LLM 将 regional 排在首位后，搜索首个实际尝试即为 regional；非法、缺失或重复动作被拒绝。
- 命令：`./run.sh --demo`
- 结果：无 API Key 完成演示，express 进入死路后恢复 depot，regional/last_mile 到达 customer，最终由本地 goal checker 验收。
- 命令：在无 `.local/.env` 的隔离副本运行 `env -i PATH="$PATH" ./run.sh`
- 结果：以配置错误退出，未输出 LLM 请求体，确认不配置时不会发起网络请求。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git diff --check`
- 结果：启动脚本语法、可执行权限和差异格式检查通过；Pylance `get_errors` 未报告错误。
- 课程谱系：Lesson 05 保持唯一父课；Lesson 04 不含显式计划步骤契约，作为代码起点不如 Lesson 05 贴合。