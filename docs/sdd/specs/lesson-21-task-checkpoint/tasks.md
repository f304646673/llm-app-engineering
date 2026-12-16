# 任务清单：lesson-21-task-checkpoint

状态：已验证

## 规格与计划

- [x] 定义 checkpoint 最小字段、提交边界和失败语义。
- [x] 登记 Lesson 06 为唯一直接演化父课。
- [x] 记录边界限制和离线验证标准。

## 实现

- [x] 选择性复制 Lesson 06 快照，去除父课虚拟环境和生成缓存。
- [x] 实现严格校验、原子保存/加载和 running/completed 状态。
- [x] 将 checkpoint 持久化接入工具执行后的规划循环，并支持恢复。
- [x] 增加单次工具执行、观察恢复和终态拒绝测试。
- [x] 完成无凭据演示、README 和 DESIGN_NOTES。

## 验证

- [x] 在本课环境运行所有离线测试。
- [x] 验证启动脚本语法、可执行权限和用户可观察的恢复流程。
- [x] 确认 `.local/`、`.venv/` 被 Git 忽略。
- [x] 记录准确命令与结果。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`
- 结果：40 项 Lesson 06 父课与新增测试通过。
- 命令：`./run.sh --demo-checkpoint`
- 结果：无凭据演示完成暂停/恢复，观察被还原，工具执行计数为 1，最终状态为 completed。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git diff --check`
- 结果：脚本语法、可执行权限和补丁格式检查通过。
- 环境：系统不支持创建 venv；无依赖课程按规则回退系统 Python。`.local/` 和 `.venv/` 路径均被忽略。
