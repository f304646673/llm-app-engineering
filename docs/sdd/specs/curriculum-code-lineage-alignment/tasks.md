# 任务清单：curriculum-code-lineage-alignment

状态：进行中

## 规格与计划

- [x] 记录用户确认的核心逐课继承和扩展唯一父课规则。
- [x] 记录 13 个已实现快照的范围、非目标和验收标准。
- [x] 将 Lesson 02 作为最小增量样板并验证（15 项测试通过）。

## 核心主线

- [x] Lesson 02 从 01 只增加结构化输出；更新代码、测试及全部课程文档。
- [x] Lesson 03 从 02 只增加单次 Tool Use；修正 README 课程路径。
- [x] Lesson 04 从 03 只增加有界执行循环。
- [x] Lesson 05 从 04 只增加显式计划与重规划。
- [x] Lesson 06 从 05 只增加上下文预算和结构化压缩。
- [x] Lesson 07 从 06 只增加当前任务的有限反馈修正。

## 扩展分支

- [x] Lesson 10 从 01 演进，只增加 Session 生命周期。
- [x] Lesson 11 从 10 演进，只增加 Session 内短期历史。
- [x] Lesson 12 从 11 演进，只增加跨会话用户事实。
- [x] Lesson 13 从 01 演进，只增加共享外部知识检索。
- [x] Lesson 14 从 04 演进，只增加固定流程状态机。

## 文档与一致性

- [x] 更新 Lesson 00–07、10–14 的 README、DESIGN_NOTES、spec、plan 和 tasks。
- [x] 更新 `LESSONS.md` 中隐含 Memory/Session 前置和 Lesson 20 错误引用。
- [x] 核查每课命令目录、父课依赖、模块清单和实际主流程一致。
- [x] 确认没有跨 Lesson 运行时源码导入。

## 验证

- [x] 每课离线单元测试通过，并按需运行直接父课回归。
- [x] 13 个 `run.sh` 均通过语法和可执行权限检查。
- [x] 确认 `.local/` 和所有 `.venv/` 忽略规则未变化。
- [x] `git diff --check` 通过。

## 验证记录

- 命令：各 Lesson 的 `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`；批量 `bash -n`/可执行位检查；`git check-ignore -v`；`git diff --check`。
- 结果：13 个课程套件通过，测试数依次为 8、11、15、22、26、24、32、35、16、20、24、14、28；13 个启动脚本有效且可执行；共享配置和独立虚拟环境均被忽略；无跨 Lesson 源码导入。

## Lesson 07 父课调整

- [ ] 将 Lesson 07 唯一代码父课从 06 调整为 05，保留 06 为相邻主题而非源码依赖。
- [ ] 同步直接继承 Lesson 07 的 Lesson 15、26，不携带 Lesson 06 上下文压缩实现。
- [ ] 核对 Lesson 16、19、20 对 Lesson 07 的可选验证契约表述仍然准确。
- [ ] 运行 Lesson 07、15、26 离线测试、启动检查和谱系/空白检查；记录本次结果。