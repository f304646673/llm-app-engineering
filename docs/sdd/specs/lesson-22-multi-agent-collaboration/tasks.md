# 任务清单：lesson-22-multi-agent-collaboration

状态：已验证

## 规格与计划

- [x] 定义委派、结构化交接、冲突策略和非目标。
- [x] 登记 Lesson 16 为唯一直接演化父课。
- [x] 记录父课接口边界和离线验证标准。

## 实现

- [x] 选择性复制 Lesson 16 快照，去除父课虚拟环境和生成缓存。
- [x] 实现 worker 分工、依赖顺序、handoff 校验和冲突安全合并。
- [x] 将 Lesson 16 TaskContract 接入协调流程和 CLI。
- [x] 增加成功、缺失依赖和冲突离线测试。
- [x] 完成 README、DESIGN_NOTES 和可执行演示。

## 验证

- [x] 在本课环境运行所有离线测试。
- [x] 验证启动脚本、交互输出及退出行为。
- [x] 确认 `.local/`、`.venv/` 被 Git 忽略。
- [x] 记录准确命令与结果。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`
- 结果：6 项离线委派、handoff、冲突和入口测试通过。
- 命令：`./run.sh --demo` 与 `printf 'Find shipping status for ORD-1001\\n' | ./run.sh`
- 结果：无凭据演示与普通标准输入流程均完成委派，合并来源为 lookup_order、lookup_shipment。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git diff --check`
- 结果：脚本语法、可执行权限和补丁格式检查通过。
- 环境：系统不支持创建 venv；无依赖课程按规则回退系统 Python。`.local/` 与 `.venv/` 路径均被忽略。
