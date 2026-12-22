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
- [x] 首次启动时自动准备虚拟环境，并为无依赖场景保留系统 Python 回退。

## 验证

- [x] 运行所有离线测试。
- [x] 验证初始化、工具发现和调用协议顺序。
- [x] 验证首次启动、脚本语法、可执行权限和忽略规则。
- [x] 记录验证结果。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`
- 结果：32 项继承及新增离线测试通过。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git diff --check`
- 结果：启动脚本语法和权限、补丁格式检查通过。
- 行为：mock Server 收到 initialize→tools/list→tools/call；目录筛选的候选被映射至上下文，工具结果结构化返回。
- 启动修复：隔离副本首次及重复运行 `./run.sh` 均自动处理虚拟环境并进入既有配置检查；无 API 请求。
- 测试：`python3 -m unittest discover -s tests -v`，32 项通过。当前系统缺少 `ensurepip`，启动器按无第三方依赖规则回退系统 Python。
- 检查：`bash -n run.sh`、`test -x run.sh`、`git check-ignore .venv`、`git diff --check` 均通过。