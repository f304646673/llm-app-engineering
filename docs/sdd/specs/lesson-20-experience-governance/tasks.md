# 任务清单：lesson-20-experience-governance

状态：已验证

## 规格与计划

- [x] 明确经验治理范围、验收行为和非目标。
- [x] 登记 Lesson 15 为唯一直接演化父课。
- [x] 记录增量方案和离线验证标准。

## 实现

- [x] 选择性复制 Lesson 15 快照并创建独立课程环境。
- [x] 实现治理状态机、证据合并、冲突 supersede、obsolete 与限量清理。
- [x] 支持 v1 读取和 v2 原子写入，保证检索只返回 active。
- [x] 集成入口和流程事件，完成 README 与 DESIGN_NOTES。
- [x] 增加离线治理及入口测试，保留继承的模型日志边界。

## 验证

- [x] 在本课环境运行所有离线测试。
- [x] 运行启动脚本并验证语法及可执行权限。
- [x] 确认 `.local/`、`.venv/` 被 Git 忽略。
- [x] 记录准确命令与结果。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`
- 结果：50 项父课及新增离线测试通过。
- 命令：`./run.sh --demo-governance`
- 结果：真实启动器在无需密钥的情况下展示 created、merged、superseded 和 obsolete 检索过滤。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git diff --check`
- 结果：脚本语法、可执行权限和补丁格式检查通过。
- 环境：系统不支持创建 venv；无依赖课程按规则回退系统 Python。`.local/` 与 `.venv/` 路径均被忽略。
