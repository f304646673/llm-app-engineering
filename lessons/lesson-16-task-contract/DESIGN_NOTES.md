# Lesson 16 设计说明

## 相较代码起点的增量

唯一代码起点为 Lesson 05。本课选择性保留规划循环、订单工具、ContextBuilder、模型客户端和结构化 final 契约，在规划调用之前新增 `app/task/contract.py`。不复制 Lesson 07 的反馈执行器；只采用“完成条件应能被确定性检查”的接口思想。

## 数据契约

`TaskContract` 包含 `goal`、`constraints`、`assumptions`、`success_criteria` 和可选 `order_id`。CLI 将其渲染为 JSON user message，连同既有 system/tool 背景传给 `PlanningAgent.run()`。订单/物流意图必须包含合法 `ORD-1234` 标识，否则需要一次澄清；不完整澄清不能启动模型。

## 模型供应商协议边界

契约构造器只接收用户文本并返回内部 dataclass，不依赖模型供应商协议。ModelClient 仍处理外部请求，规划器仍按 Lesson 05 的动作协议执行计划。final 来源检查沿用父课行为。

## 局限与非目标

意图识别只支持示例订单/物流关键词与订单号格式，不解决开放域语义歧义。成功条件由教学应用代码定义，不是模型自行声明。Lesson 15 的经验检索不属于代码起点或运行依赖。