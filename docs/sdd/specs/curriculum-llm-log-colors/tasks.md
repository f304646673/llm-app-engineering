# 任务清单：curriculum-llm-log-colors

状态：已验证

## 规格与计划

- [x] 定义上下文、模型响应和流程事件的类别标签与颜色契约。
- [x] 明确覆盖 Lesson 00–07、10–14 全部已实现课程。
- [x] 更新请求体与返回体需求，覆盖实际发送 JSON 和完整 HTTP 响应 JSON。
- [x] 定义 INFO 级 Python 日志统一颜色及非 TTY 验收规则。

## 实现

- [x] 在各课程 `app/console.py` 中提供完整请求体/返回体 JSON 输出函数。
- [x] 更新全部 ModelClient 在发送前打印实际请求 body、收到后打印完整响应 body。
- [x] 覆盖 HTTP 错误 body 和无法解析 JSON 的原始响应文本。
- [x] 更新全部课程测试，验证 body 完整性、分色、顺序、flush 和凭据遮盖。
- [x] 更新项目宪章与 SDD 通用日志验收要求。
- [x] 在所有课程 console 中提供统一 INFO 日志颜色配置，并更新入口调用。
- [x] 增加 TTY 蓝色与非 TTY 无 ANSI 的 INFO 日志测试。

## 验证

- [x] 运行全部 13 门课程离线测试。
- [x] 验证完整请求/响应 body、TTY 分色、逐行 flush、非 TTY 无 ANSI 与凭据遮盖。
- [x] 运行 `git diff --check`。
- [x] 运行全部 13 门课程离线测试并记录新总数。

## 验证记录

- 全部 13 门课程的独立离线测试通过，共 306 项：`.venv/bin/python -m unittest discover -s tests -q`。
- Lesson 00 错误响应专项测试验证 HTTPError JSON body 遮盖 API Key，以及非法 JSON body 原文输出并遮盖 API Key。
- 所有课程请求体和返回体均使用对应颜色/标签、同步 flush；非 TTY 输出保持纯文本；Authorization header 未进入日志。
- 所有课程的 INFO 日志均在 TTY 上使用蓝色，在非 TTY 下无 ANSI；13 个入口通过 `.venv/bin/python -m py_compile main.py`。
- `git diff --check` 已运行；未发现空白错误。