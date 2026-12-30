# 实施计划：lesson-20-experience-governance

## 起点

- 课程定位：扩展：经验治理。
- `LESSONS.md` 中登记的代码起点：Lesson 15。
- 唯一直接演化父课：Lesson 15。
- 选择理由：Lesson 15 已具备经验证经验保存和相似任务检索；当前缺口正是同一经验的合并、冲突更新和退役。
- 必须保持：Lesson 05 风格的逐步规划、通用触发词提取、证据来源、`render_experiences` 和 final 来源门槛通过后才写入的约束。
- 选择性复制 Lesson 15 的配置、模型、上下文、规划、工具、输出和测试边界；不纳入自动修正重试或上下文压缩。

## 设计

- 新增 `app/memory/governance.py`：管理 active/superseded/obsolete 状态、证据合并、冲突替换、淘汰与 v1 迁移。
- 更新入口把 ExperienceStore 替换为 ExperienceGovernance；检索只取 active 项，逐步工具流程完成且 final 来源集合与成功工具集合一致后才治理写入，不进行自动纠错重试。
- v2 数据记录状态和修订序号；新旧写入都通过临时文件原子替换。
- CLI 给出可复现的本地冲突/合并/obsolete 故事；主模型工作流仍可运行，单元测试不需要网络。

## 增量演进

仅从 Lesson 15 选择性复制源码。新治理模块在本课独立维护数据格式和状态机；复用同课 `ExperienceStore` 的通用触发词提取及经验呈现契约。继承入口必须改为治理存储，否则过时项仍会被检索；因此修改 `main.py` 和 `app/memory/__init__.py`。

## 通用流程日志

沿用 Lesson 15 的 `app/console.py`、`ModelClient.complete()` 和工具注册边界，不改变模型请求/响应日志；新治理事件只在治理流程中用现有 `print_process` 输出，不回放或伪造模型轨迹。凭据不进入事件内容。

## 风险与决定

- 以触发词完全一致作为同一经验键，避免相似任务被错误合并。
- 冲突时最新已验证轨迹胜出；旧经验保留为 superseded，检索严格过滤非 active。
- 非活动记录按确定性插入顺序限量保留，不以当前时间构造不稳定测试。

## 验证计划

- 针对性测试覆盖证据合并、冲突 supersede、obsolete、清理、v1 升级和损坏文件拒绝。
- 运行全课离线 unittest、`./run.sh`、`bash -n run.sh`、`test -x run.sh`、`git diff --check`。
- 检查 `.local/` 与 `.venv/` 忽略规则。
