# 任务清单：lesson-13-rag-retrieval

状态：已完成

## 规格与计划

- [x] 将 Lesson 01 登记为唯一代码起点，明确选择性继承模块。
- [x] 将目标限定为共享知识检索和单次客服请求，不携带跨请求状态。

## 实现

- [x] 保留 Lesson 01 的 ContextBuilder、ModelClient、配置、console 和本地检索器。
- [x] 将入口收敛为一次查询，把有限命中文档注入当前 Context 并展示来源。
- [x] 删除 Session、Memory 及对应旧状态测试。
- [x] 更新 README、DESIGN_NOTES 和单次请求集成测试。
- [x] 在检索决策路径实时输出查询、命中候选、分数、排序、top-k 选择与正文，记录无匹配情况并遮盖凭据。
- [x] 增加离线集成测试，验证检索日志内容与实际命中一致且先于模型调用，并覆盖无匹配。
- [x] 更新 README 与 DESIGN_NOTES，展示完整 RAG 运行过程日志。

## 验证

- [x] Lesson 13：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`，18 项通过。
- [x] Lesson 01 父课：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`，11 项通过。
- [x] `bash -n run.sh` 与 `test -x run.sh`：通过。
- [x] 单测覆盖稳定 top-k、空结果、输入/文件错误、来源注入和模型请求上下文。
- [x] Python 文件不再导入 Session、Memory、Workflow 或其他 Lesson 源码。
- [x] `git diff --check`：通过。
- [x] Lesson 13 全套离线测试（18 项）；命中/未命中及凭据脱敏集成测试通过。
- [x] 日志顺序与内容测试确认检索开始、候选排序、top-k 选择和正文在 ModelClient 调用前输出。
- [x] `get_errors`：修改的 Python 文件未发现错误；`git diff --check`：通过。