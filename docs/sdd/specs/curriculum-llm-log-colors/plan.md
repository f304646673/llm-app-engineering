# 实施计划：curriculum-llm-log-colors

## 起点

- 课程定位：跨课程一致性修复，不是新增 Lesson。
- 覆盖范围：Lesson 00–07、10–14 共 13 个已实现课程快照。
- 代码来源：每个 Lesson 仅修改其自己的日志模块、ModelClient、Agent 执行器和离线测试；不复制或导入其他 Lesson 源码。

## 设计

- 在每份 `app/console.py` 中提供格式化实际 JSON 请求体、完整返回体及流程事件的日志函数。
- 所有 ModelClient 在网络发送前打印与传输内容一致的请求 body，在收到响应后打印完整 JSON body；保留已有上下文与归一文本日志。
- Lesson 05–07 由规划 Agent 在模型调用前负责上下文日志，ModelClient 负责完整请求/响应 body 日志。
- 使用青色请求体/上下文、绿色返回体/响应正文、洋红色其他流程事件；非 TTY 去除颜色，所有输出逐条 flush。
- 在各课 `app/console.py` 中加入可复用的 logging 初始化/级别格式器，由每课入口调用；INFO 在 TTY 上统一为蓝色，在非 TTY 上保持纯文本。
- 更新对应离线测试和全局 SDD，使标签、颜色和安全边界可回归验证。

## 通用流程日志

- 请求体与返回体使用独立标签及独立 TTY 颜色；保留现有上下文和 `[流程]` 事件日志。
- 继续遮盖 API Key，绝不输出 Authorization header；响应 envelope 作为用户明确要求的返回 body 打印，并非诊断日志。
- 请求日志从实际序列化请求对象生成，返回日志从本次 HTTP 响应 body 生成；不可用事后摘要或单独 content 替代。

## 风险与决定

- 部分旧测试依赖日志正文关键词；保留既有稳定消息短语，新增类别标签，不破坏课程入口的顺序断言。
- 核心 Agent 课程在执行器中打印上下文，因此颜色统一需同时更新 Agent 测试与 ModelClient 测试。
- INFO 日志通过 Python logging 写入 stderr，与 stdout 流程事件分开；颜色格式器仅改变 ANSI 表示，不改变日志级别、消息或目标流。

## 验证计划

- 13 门课程分别运行离线 unittest。
- 05–07 额外覆盖规划/反馈主流程，确认上下文在请求前，响应与工具事件顺序正确。
- 验证 TTY 分色/flush、非 TTY 无 ANSI、凭据/认证头不泄漏、实际请求字段完整，以及完整响应 envelope 可见。
- 验证各课 INFO 日志在 TTY 上使用统一蓝色，重定向时没有 ANSI。
- 执行 `git diff --check`。