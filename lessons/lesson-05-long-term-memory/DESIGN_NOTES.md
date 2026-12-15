# Lesson 05 模块增量与接口说明

## 相较 Lesson 04 新增的需求

Session 结束后短期历史消失；用户希望在新 Session 中继续使用自己明确提供的少量偏好。

## 模块演进

| 模块 | 演进 | 解决的问题 |
| --- | --- | --- |
| `app/memory/short_term.py` | 从 Lesson 04 复制 | 继续按 Session 保存近期对话，不跨会话共享 |
| `app/memory/long_term.py` | 新增 `LongTermMemoryStore` | 按 user_id 持久化用户明确要求记住的事实 |
| `main.py` | 新增记忆命令和 context 注入 | 展示事实由用户显式创建、读取、删除，并影响新 Session 请求 |
| `tests/test_long_term_memory*.py` | 新增 | 验证持久化、用户隔离、错误文件保护和真实请求集成 |

## 数据契约

长期存储为 JSON 对象，键是非空 user_id，值是字符串事实数组。`remember()` 只追加非空事实；`get_facts()` 返回列表副本；`forget()` 接受从 1 开始的序号并返回删除事实。文件缺失视为空存储；非法 JSON 或结构抛出 `MemoryStorageError`，不会被覆盖。写入通过同目录临时文件和 `os.replace` 完成。

主流程只把当前 user_id 的事实追加进 system 背景。短期 Memory 仍使用 Session ID 保存 role/content 消息，模型客户端与供应商协议不变。

## 协议边界与局限

长期 Memory、短期 Memory 均不依赖模型供应商协议。用户事实不会自动从模型输出提取。简单文件写入不适用于多进程并发，事实注入也没有 token 预算；这些超出本课范围。