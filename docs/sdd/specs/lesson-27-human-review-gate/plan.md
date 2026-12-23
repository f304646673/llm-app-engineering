# 实施计划：lesson-27-human-review-gate

## 起点

- 课程定位：扩展：人工介入。
- 唯一直接演化父课：Lesson 03 Function calling / Tool use。
- 选择理由：Lesson 03 已有一次模型工具请求到注册表执行的明确边界；本课只在执行前增加人类决策，不需要长任务 checkpoint。
- 承接模块：ModelClient、ContextBuilder、工具动作协议、`complete_with_one_tool`、ToolRegistry 和 `app/console.py`。
- 不引入：Lesson 21 checkpoint、规划器、跨进程存储、多工具循环。

## 设计

- 在 `complete_with_one_tool` 增加可选审核回调；默认本课入口始终提供审核门。
- 数据流：模型返回 tool_call → 解析 → 展示原提案 → approve/modify/reject → 注册表校验并执行获准调用 → 模型生成 final。
- 系统指令必须给出解析器接受的精确 `tool_call` 字段结构；README 提供可直接输入的订单查询句和审核步骤。
- approve 保留原参数；modify 只替换 arguments JSON object；reject 使用专用拒绝异常结束当前请求，不发起第二次模型请求。
- 直接 final 不调用审核回调；它仍由既有结构化响应 parser 校验。
- `--demo` 注入固定模型响应和决策输入，不使用 API 或网络。

## 增量演进

仅从 Lesson 03 选择性承接请求/工具流程。审核状态只存在于当前 Python 调用中；不新增 checkpoint schema、文件存储或恢复入口。修改参数不绕过 ToolRegistry，拒绝路径在执行前停止。

## 日志与边界

- 复用 Lesson 03 的实时模型、工具和 console 日志。
- 审核提案和决定必须先于工具执行日志；日志通过原有 secret redaction。
- Lesson 03 原始 runner 默认仍可用于父课测试；Lesson 27 在入口显式启用 reviewer。

## 验证计划

- 针对性测试：`python3 -m unittest discover -s tests -v`。
- 覆盖 approve、修改参数、reject、非法修改、final 直返及执行/模型调用顺序。
- 启动检查：`bash -n run.sh`、`./run.sh --demo`、确认启动脚本可执行。
- 父课回归：在 Lesson 03 运行 `python3 -m unittest discover -s tests -v`。
