# 任务清单：lesson-20-experience-governance

状态：已验证

## 规格与计划

- [x] 明确经验治理范围、验收行为和非目标。
- [x] 确认 Lesson 15 为唯一直接演化父课，并同步其逐步规划/final 来源门槛契约。
- [x] 记录增量方案和离线验证标准。

## 实现

- [x] 选择性复制 Lesson 15 快照并创建独立课程环境。
- [x] 实现治理状态机、证据合并、冲突 supersede、obsolete 与限量清理。
- [x] 支持 v1 读取和 v2 原子写入，保证检索只返回 active。
- [x] 同步入口、README 与 DESIGN_NOTES，移除继承反馈重试/压缩的描述及依赖。
- [x] 增加离线治理及入口测试，保留继承的模型日志边界。

## 验证

- [x] 在本课目录使用当前可用的 Python 解释器运行所有离线测试；环境不支持课程 venv 时记录回退情况。
- [x] 运行启动脚本并验证语法及可执行权限。
- [x] 确认 `.local/`、`.venv/` 被 Git 忽略。
- [x] 记录准确命令与结果。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`
- 结果：47 项继承规划/工具/输出与新增治理离线测试通过。
- 命令：`bash -n run.sh`、`test -x run.sh`、`./run.sh --demo-governance`
- 结果：脚本语法/权限通过，治理演示显示 created、merged、superseded、obsolete 与 active 检索过滤。当前验证机没有课程 `.venv/bin/python`，测试使用可用系统 Python；未调用真实模型 API。
- 环境：系统不支持创建 venv；无依赖课程按规则回退系统 Python。`.local/` 与 `.venv/` 路径均被忽略。
