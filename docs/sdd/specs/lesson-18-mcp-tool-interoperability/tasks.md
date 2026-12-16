# 任务清单：lesson-18-mcp-tool-interoperability

状态：已验证

## 规格与计划

- [x] 确认 MCP 范围、离线场景和验收标准。
- [x] 记录 Lesson 17 唯一父课及协议适配边界。

## 实现

- [x] 建立 Lesson 17 独立快照。
- [x] 实现 MCP JSON-RPC 客户端、描述适配和本地 mock Server。
- [x] 将 MCP 发现和调用组合进可运行 CLI。
- [x] 补充 README、DESIGN_NOTES 和离线测试。

## 验证

- [x] 运行所有离线测试。
- [x] 验证初始化、工具发现和调用协议顺序。
- [x] 检查启动脚本、忽略规则和文档。
- [x] 记录验证结果。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`
- 结果：32 项继承及新增离线测试通过。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git diff --check`
- 结果：启动脚本语法和权限、补丁格式检查通过。
- 行为：mock Server 收到 initialize→tools/list→tools/call；目录筛选的候选被映射至上下文，工具结果结构化返回。