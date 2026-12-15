# Lesson 03 计划：Session 隔离与生命周期

## 起点

- 前一课：`lesson-02-context-engineering`。
- 复制配置、通用 `app/console.py` 流程日志、ModelClient、ContextBuilder 及其测试，保持调用协议不变。

## 设计

- 新增 `app/session/SessionStore`，用内存字典和唯一 ID 管理 Session。
- Session 元数据与消息历史分离；短期 Memory 留给 Lesson 04。
- 将前课客服指令、背景和 ModelClient 请求流程保留在入口中；支持普通文本连续请求、创建并行 Session、列出/切换/关闭会话。
- 使用 Session ID 在应用侧选择目标会话并关联日志，但不把 Session 元数据塞入 prompt；不保存历史，避免提前引入 Lesson 04 的 Memory。
- CLI 退出或中断时清理该用户剩余的活动 Session。
- 添加 `DESIGN_NOTES.md` 解释 Session 数据、职责边界及继承的模型接口。
- 保持标准库依赖、每课独立环境和启动脚本约定。

## 增量演进

新增 Session 模块，不修改继承的 ContextBuilder 或 ModelClient。后续加入历史存储时，再由应用流程传递 Session ID。

## 验证计划

- 测试创建/查询、同用户多会话、关闭隔离、重复关闭和无效 ID。
- 运行继承的 ContextBuilder、ModelClient 测试。
- 添加离线集成测试，验证并行会话路由、单独关闭后另一会话仍可请求、退出清理及继承的 ContextBuilder 消息。
- 保留并扩展继承的流程日志测试，验证当前 Session 上下文、模型响应顺序、颜色/flush、非 TTY 纯文本和凭据遮盖。
- 验证 CLI 缺少配置时可清晰退出；真实模型调用只在用户配置 API Key 后手动执行。