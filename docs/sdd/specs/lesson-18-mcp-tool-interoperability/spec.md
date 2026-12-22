# 功能规格：lesson-18-mcp-tool-interoperability

状态：已验证

## 问题

Lesson 17 的工具发现和调用使用本地约定；接入不同工具服务仍需定制目录和调用代码。

## 用户场景

作为工具型 Agent 的开发者，我希望通过 MCP 的初始化、工具列表和工具调用消息接入不同 Server，同时保留现有 Agent 选择逻辑。

## 目标

- 定义最小 MCP JSON-RPC 客户端适配，映射 initialize、tools/list 和 tools/call。
- 用本地模拟 Server 离线验证协议消息及结果映射。
- 保持任务发现候选与 MCP 协议传输边界分离。

## 非目标

- 不实现 MCP 完整能力、网络传输、资源、提示模板或订阅。
- 不把协议适配与工具选择逻辑合并。
- 不依赖特定模型供应商协议。

## 功能要求

- **FR-1：** 初始化请求使用 JSON-RPC 2.0 并协商 MCP 协议版本。
- **FR-2：** 客户端可读取 Server tools/list 响应并映射到 Lesson 17 工具描述。
- **FR-3：** 工具选择后以 tools/call 发送名称和参数，并返回结构化结果或 MCP 错误。
- **FR-4：** 本地 mock Server 可记录请求并离线返回协议响应。
- **FR-5：** 既有 ToolCatalog 仍负责任务候选选择，MCP adapter 负责发现/调用 transport。

## 验收标准

- **AC-1：** mock 流程收到 initialize、tools/list、tools/call 三类请求并返回对应响应。
- **AC-2：** Server 工具清单可转换成 Lesson 17 的候选描述，任务选择结果与本地目录行为相同。
- **AC-3：** tools/call 返回的结构化内容传回现有执行接口；未知方法、错误响应和无效结果明确失败。
- **AC-4：** 全部测试离线运行，不启动外部服务。
- **AC-5：** 首次运行 `run.sh` 会自动创建 `.venv`；平台不支持创建虚拟环境时，因本课无第三方依赖而回退系统 Python。

## 约束

- 唯一代码父课 Lesson 17；选择性承接 ToolCatalog、模型/结构化输出与 CLI 交互边界。
- MCP protocol adapter 不接管 Agent 决策；不把 Lesson 03/16 源码作为额外父课。
- 只实现课程明确使用的协议子集，使用标准库 JSON。

## 验证方式

- `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- `bash -n run.sh`、`test -x run.sh`。
- 在没有 `.venv` 的临时课程副本中运行 `./run.sh`，确认环境自动创建并进入既有配置检查。
- 使用 mock transport 检查真实 JSON-RPC 请求顺序和结果映射。