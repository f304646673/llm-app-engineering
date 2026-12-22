# 任务清单：lesson-16-task-contract

状态：已验证

## 规格与计划

- [x] 明确模型负责自然语言缺项识别、程序负责协议校验和规划门控。
- [x] 更新规格、验收标准及 Lesson 05 唯一父课实施计划。

## 实现

- [x] 从 Lesson 05 选择性建立独立快照。
- [x] 实现严格 intake 协议解析、动态缺项与任务契约数据结构。
- [x] 实现有界澄清循环，将每轮问题和回答传回 intake。
- [x] 仅在契约完整后调用父课规划器，并注入完整契约。
- [x] 更新 README、DESIGN_NOTES、入口和离线测试，展示模型参与及校验边界。

## 验证

- [x] 运行本课离线测试。
- [x] 验证未 ready 时不调用规划器，ready 后上下文包含契约字段。
- [x] 检查启动脚本、忽略规则和课程文档。
- [x] 记录本次变更的实际验证结果。

## 验证记录

- 命令：`PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- 结果：39 项测试通过，覆盖动态 intake、工具契约校验、用户输入来源、澄清轮数、规划门控及父课回归。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git check-ignore -v .local/.env lessons/lesson-16-task-contract/.local/experiences.json lessons/lesson-16-task-contract/.venv`
- 结果：启动脚本语法和权限正确；共享配置、课程本地状态及虚拟环境均被忽略。
- 命令：检查修改的 Python 文件并运行 `git diff --check -- docs/sdd/specs/lesson-16-task-contract lessons/lesson-16-task-contract`
- 结果：未发现 Python 错误；diff 检查通过。未发起真实模型 API 请求。