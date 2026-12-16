# 任务清单：lesson-02-structured-output

状态：已验证

## 规格与计划

- [x] 在 `spec.md` 中确认范围和验收标准。
- [x] 在 `plan.md` 中记录增量实现方案。

## 实现

- [x] 从 Lesson 01 选择性延续 config、console、context、model 模块。
- [x] 只新增严格 JSON 输出解析器与单次请求字段展示。
- [x] 移除 Session、Memory、RAG 模块及其专属测试。
- [x] 添加 parser 和离线单次请求集成测试。
- [x] 更新 README 与 DESIGN_NOTES，突出相较 Lesson 01 的最小差异。

## 验证

- [x] 运行本课离线测试及启动脚本语法检查。
- [x] 验证 schema 错误拒绝、有效字段展示和失败退出。
- [x] 确认虚拟环境和本地配置保持忽略。

## 补充任务：统一流程日志

- [x] 沿用 Lesson 01 的 `app/console.py`，在 ModelClient 边界展示最终结构化输出约束上下文和原始模型文本。
- [x] 测试日志请求与 parser 输入实际一致，并验证顺序、TTY 颜色/flush、非 TTY 无 ANSI、无凭据。
- [x] 更新 README 中的日志行为说明和代表性交互。

## 验证记录

- 命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- 结果：15 项通过；`bash -n run.sh`、`test -x run.sh` 及仓库级 `.local/.env`、课程 `.venv/` 忽略规则检查通过。