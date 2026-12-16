# 实施计划：lesson-19-branch-search

## 起点

- 定位：扩展：搜索。
- 唯一代码父课：Lesson 05，提供显式计划与步骤概念。
- Lesson 07 的结果验证契约仅作接口参考；Lesson 16 任务契约、Lesson 17 工具目录均非依赖。
- 选择性复制 Lesson 05 的必要规划/上下文/工具/模型/输出和日志模块。

## 设计

- 新增 `app/planning/branch_search.py`：预算内 DFS、分支栈、状态快照、回退与轨迹。
- 新增确定性拼图路线环境，状态为位置，动作只能改本地状态。
- 契约包含目标位置与禁行条件；终态由本地 checker 判定。
- CLI 默认运行可离线演示的示例；不触发模型或外部副作用。

## 增量演进

Lesson 05 是唯一父课。应用仍呈现显式候选计划，但新增分支轨迹/预算；不复制 Lesson 07 验证器源码。

## 验证计划

- 离线 unittest 覆盖回退、状态恢复、路径验收和预算耗尽。
- `bash -n run.sh`、`test -x run.sh`、`git diff --check`。