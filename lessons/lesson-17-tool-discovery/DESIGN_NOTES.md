# Lesson 17 设计说明

## 相较代码起点的增量

唯一代码父课为 Lesson 03。选择性承接模型客户端、一次工具调用协议、结构化响应和白名单执行。新增 `app/tools/catalog.py`，将能力描述与候选检索从执行器中分开。Lesson 16 只提供任务文本契约思想，不复制其代码。

## 数据契约

`ToolDescriptor` 包含工具名称、自然语言用途、单一参数名和触发词集合。`ToolCatalog.discover(task)` 返回与任务至少共享一个词项的有序候选。main 只将候选名称对应的注册工具描述写入 system background；模型返回的名称和参数仍由 `ToolRegistry.execute()` 精确校验。

本课注册了订单状态、物流追踪和退货政策三个本地只读能力。每项使用固定示例数据；无效名称、额外参数或格式错误的 ID 都会失败。

## 模型供应商协议边界

目录和注册表只使用内部 `ToolDescriptor`、名称和参数字典。`ToolProtocol` 负责模型 JSON 到内部 `ToolCallRequest` 的解析，ModelClient 管理供应商 HTTP 细节；目录不依赖供应商的工具 schema。

## 局限与非目标

候选发现使用精确词项重合，不提供 embedding、网络服务目录、访问控制或 MCP 互操作。Lesson 18 承担跨工具服务协议接入；本课不引入动态网络执行。