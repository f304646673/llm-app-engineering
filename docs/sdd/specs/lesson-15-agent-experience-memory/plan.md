# 实施计划：lesson-15-agent-experience-memory

## 起点

- 课程定位：扩展：经验。
- `LESSONS.md` 中唯一推荐代码起点：Lesson 07。
- 选择理由：Lesson 07 已有通过最终来源检查的工具执行轨迹，能提供可靠的经验入库证据。
- 其他能力依赖：Lesson 12 只提供原子 JSON 持久化契约参考，不复制其用户事实源码。
- 保持的接口：Lesson 07 的 `PlanningAgent.run()`、`PlanningRunResult`、`SupportResponse`、`ToolExecution`、`ToolRegistry` 和 `ContextBuilder` 契约。
- 选择性复制/不引入：只纳入一条任务所需的规划、反馈、ContextBuilder、工具、模型和日志模块；不复制 AgentContextManager，不带 Session、用户 Memory、RAG 或 Workflow。

## 设计

- 新增 `app/memory/experience.py`：定义经验条目、关键词归一/相似度检索、原子 JSON store 和存储异常。
- 在 `main.py` 任务入口加载适用经验并追加到系统背景；只在 `PlanningAgent.run()` 返回已通过 final checker 的结果后，根据任务词项、成功工具序列与来源证据保存经验。
- 将一个模型计划的 `steps` 作为有序执行批次，全部步骤执行后再请求模型基于观察重规划；参数支持结构化前序工具字段引用，并且只允许读取已成功执行的观察结果。
- 将最高相关命中工具序列作为 `PlanningAgent` 的可选执行偏好；在当前批次内优先排列匹配的计划步骤，使用该计划步骤当前生成的参数。若无匹配则记录偏离并保留模型顺序，不从经验中回放参数；若重排会使结构化引用先于其来源工具，则保留模型顺序并停用该经验偏好。
- 步骤执行错误或依赖引用缺失时停止当前批次，将错误反馈给下一次模型请求，避免执行依赖未满足的后续步骤。
- 经验只保存通用触发词、工具名序列和来源名，不保存任务原文、工具参数或答复摘要。
- 使用本课 `.local/experiences.json` 保存运行状态；创建目录由 store 处理。
- 以 Lesson 07 的离线 mock 测试模式，验证经验检索如何改变实际请求上下文，而非只测试独立 store。

## 增量演进

本课代码只从移除上下文压缩后的 Lesson 07 快照选择性复制。Lesson 12 的存储形式仅作为契约参考，在本课内单独实现经验 JSON schema；不依赖其他课程源码。

## 通用流程日志

- 沿用 Lesson 07 的 `app/console.py` 和 ModelClient/工具实际执行边界。
- 在首轮上下文前同步输出命中的经验摘要；不得打印任务或工具中的密钥/参数到持久化记录。
- 不在任务完成后回放详细模型或工具轨迹。

## 风险与决定

- 关键词检索是可解释的教学基线，不等同于语义检索；通过最低相似阈值和测试阻止单个通用词误命中。
- 不持久化原任务和参数，避免把订单号等实例数据误写成未来可复用经验。
- 经验只有成功 final 返回后才保存，保证证据先于写入。

## 验证计划

- `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
- `bash -n run.sh`、`test -x run.sh`
- 隔离运行两个相似任务并断言第二个实际模型请求包含经验；再检查不相关任务上下文不包含经验。
- 用相同的离线模型计划比较无经验与有经验运行，验证经验确实改变实际工具轨迹；同时验证无匹配计划时安全回退。
- 对多步依赖计划断言两项工具在下一次模型调用前都已执行，引用值来自第一项工具真实返回；覆盖前序失败与字段缺失时停止批次和反馈。
- `git check-ignore` 检查 `.local/experiences.json` 和共享 `.local/.env`。

## 验证结果

- Lesson 15 全套离线测试：50 项通过；包含相同模型计划下有/无经验的工具轨迹对照、无匹配时回退、CLI 经验入口、多步引用和经验顺序依赖保护。
- 修改的 Python 文件：`get_errors` 未发现错误；`git diff --check` 通过。