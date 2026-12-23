# 任务清单：lesson-27-human-review-gate

状态：已验证

## 规格与计划

- [x] 在 `spec.md` 中确认范围和验收标准。
- [x] 在 `plan.md` 中记录增量实现方案。
- [x] 确认 `LESSONS.md` 中恰好登记唯一父课 Lesson 03。

## 实现

- [x] 从 Lesson 03 选择性承接独立运行所需模块。
- [x] 在单工具 runner 执行边界增加审核回调。
- [x] 实现 approve、modify 参数、reject 三种同步审核结果。
- [x] 添加离线 runner 顺序、拒绝无副作用、修改校验和 direct-final 测试。
- [x] 更新入口与 demo，确保审核发生在本次模型工具往返中。
- [x] 更新 README、DESIGN_NOTES 和模块边界，删除 checkpoint 续行叙述。
- [x] 在模型系统指令中声明解析器要求的完整工具调用 JSON 结构。
- [x] 在 README 增加可直接输入的用户请求和代表性审核交互。
- [x] 添加回归断言，确保模型上下文包含工具调用字段结构。

## 验证

- [x] 在本课环境中运行完整离线单测。
- [x] 验证 `--demo`、启动脚本语法/权限和进程退出行为。
- [x] 运行 Lesson 03 父课回归。
- [x] 确认本地密钥与虚拟环境仍被 Git 忽略。
- [x] 在下方记录实际命令和结果。

## 验证记录

- Lesson 27：`python3 -m unittest discover -s tests -v`，28 项通过；覆盖 system context 的精确 `tool_call` schema。
- 离线流程：`./run.sh --demo`，approve、modify、reject 均符合预期。
- Lesson 03 父课回归：24 项通过。
- 启动和仓库检查：`bash -n run.sh`、可执行权限、`git check-ignore`、静态诊断和 `git diff --check` 均通过。
