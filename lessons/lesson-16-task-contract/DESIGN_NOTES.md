# Lesson 16 设计说明

## 相较代码起点的增量

唯一代码起点为 Lesson 05。本课选择性保留规划循环、订单工具、ContextBuilder、模型客户端和结构化 final 契约，在规划调用之前新增 `app/task/contract.py`。不复制 Lesson 07 的反馈执行器；只采用“完成条件应能被确定性检查”的接口思想。

## 数据契约

`TaskIntake` 将原始自然语言请求和 `ToolRegistry.task_contracts()` 提供的工具 schema 发送给 intake 模型。模型返回严格的 `clarify`、`ready` 或 `unsupported` JSON。`clarify` 包含模型识别的缺失字段与生成问题；用户回答追加到历史后再次调用 intake。`TaskContractBuilder` 校验工具名、字段类型、输入正则以及缺少的必填字段是否能由更早的已选工具输出满足；模型不能越过程序校验直接声明 ready。`TaskContract` 包含 `goal`、有序 `tools`、`known_information`、`assumptions`、`constraints` 和 `success_criteria`，经验证后渲染为 JSON user message 传给 `PlanningAgent.run()`。

## 模型供应商协议边界

契约 builder 接收模型文本和本地工具 schema，返回内部 dataclass 或明确 intake 错误，不依赖模型供应商协议。`TaskIntake` 与规划器共用 ModelClient；真实请求/响应经继承的日志边界输出。规划器仍按 Lesson 05 的动作协议执行计划，final 来源检查沿用父课行为。

## 局限与非目标

动态理解依赖 LLM 的结构化 intake 输出，可能受模型误判影响；程序通过注册工具目录、严格 JSON 协议、字段格式校验和有限澄清轮数限制风险，但不声称覆盖任意领域。稳定约束和成功条件由教学应用代码定义，不是模型自行声明。Lesson 15 的经验检索不属于代码起点或运行依赖。