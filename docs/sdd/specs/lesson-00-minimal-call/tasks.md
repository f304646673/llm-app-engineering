# Lesson 00 任务清单

状态：已验证

## 实现

- [x] 添加基于环境变量的配置和最小模型客户端。
- [x] 添加单次调用 CLI 和可执行前台启动脚本。
- [x] 添加 mock 离线测试和使用说明。
- [x] 为模型调用添加 INFO 级完整交互日志、颜色区分和凭据遮盖。
- [x] 在 CLI 配置日志级别并更新使用文档。
- [x] 添加完整正文、颜色标记和 API Key 不泄露的离线测试。
- [x] 添加模型请求/响应接口和模块职责说明，并从 README 链接。

## 补充任务：统一流程日志

- [x] 新增可供后续 Lesson 继承的 `app/console.py`，提供 TTY/非 TTY 感知的实时流程输出。
- [x] 在 ModelClient 调用边界按顺序展示实际待发 role/content，响应文本返回后即时展示；传输 payload 不再作为 INFO 流程日志。
- [x] 更新离线测试，覆盖顺序、内容、TTY 颜色与 flush、非 TTY 无 ANSI、凭据不泄露。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- `.venv/bin/python -m unittest discover -s tests -v`：通过，4 项测试。
- `bash -n run.sh`：通过。
- 通过 `run.sh` 执行真实 API 冒烟测试：按要求返回 `API_OK`。
- `.venv/bin/python -m unittest discover -s tests -v`：通过，5 项测试。
- 流程日志实时显示实际上下文和抽取后的模型文本；TTY 着色/flush、非 TTY 无 ANSI，API Key 已遮盖，不输出供应商 envelope。
- 追加流程日志验证：`PYTHONPATH=. /usr/bin/python3 -m unittest discover -s tests -q` 通过，8 项；`bash -n run.sh`、`test -x run.sh` 通过。