# 任务清单：lesson-22-multi-agent-collaboration

状态：已验证

## 规格与计划

- [x] 定义委派、结构化交接、冲突策略和非目标。
- [x] 登记 Lesson 16 为唯一直接演化父课。
- [x] 记录模型 worker 的责任边界和离线验证标准。

## 实现

- [x] 选择性复制 Lesson 16 快照，去除父课虚拟环境和生成缓存。
- [x] 实现角色化 LLM worker、单工具调用校验、依赖顺序、handoff 校验和冲突安全合并。
- [x] 将 Lesson 16 TaskContract 接入协调流程和 CLI。
- [x] 增加 mock LLM、缺失依赖、非法调用和冲突离线测试。
- [x] 完成 README、DESIGN_NOTES、LLM 使用步骤和无密钥 demo。

## 验证

- [x] 在本课环境运行所有离线测试。
- [x] 验证默认 LLM 入口的配置检查、离线 demo、交互输出及缺失配置退出。
- [x] 确认 `.local/`、`.venv/` 被 Git 忽略。
- [x] 记录准确命令与结果。

## 验证记录

- 命令：`PYTHONPATH=. python3 -m unittest discover -s tests -v`（在 Lesson 22 目录执行）
- 结果：10 项离线测试通过，覆盖两个角色模型调用、tracking number handoff、缺失依赖跳过、非法调用拒绝、冲突合并和完整 HTTP body 日志。
- 命令：`./run.sh --demo`
- 结果：无凭据完成确定性多 Agent 流程，订单与配送 worker 顺序执行，来源合并为 lookup_order、lookup_shipment。
- 命令：在无 `.local/.env` 的隔离副本运行 `printf 'Find shipping status for ORD-1001\\n' | env -i PATH="$PATH" ./run.sh`
- 结果：默认 LLM 入口因 `LLM_API_KEY` 缺失退出（状态码 2），未输出模型请求体、未发起网络请求。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git check-ignore .local/.env .venv/`、`git diff --check`
- 结果：脚本语法、执行权限、忽略规则和差异格式检查通过；Python 静态诊断未报告错误。
