# 任务清单：lesson-17-tool-discovery

状态：已验证

## 规格与计划

- [x] 确认需求、非目标和验收标准。
- [x] 记录 Lesson 03 唯一父课与 Lesson 16 输入契约依赖。

## 实现

- [x] 建立 Lesson 03 独立快照并实现工具目录发现。
- [x] 将候选集连接到真实模型上下文和白名单执行接口。
- [x] 添加 README、DESIGN_NOTES 和离线测试。

## 验证

- [x] 运行课程离线测试。
- [x] 检查不同任务候选及上下文差异。
- [x] 检查启动脚本、忽略规则和文档。
- [x] 记录验证结果。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`
- 结果：28 项继承及新增离线测试通过。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git check-ignore -v .local/.env .local/tool_catalog.json`、`git diff --check`
- 结果：启动脚本和忽略规则检查通过；本地凭据与运行数据均不提交。
- 行为：订单物流与退货政策任务进入不同候选上下文；不相关请求无工具候选；未注册工具被拒绝。