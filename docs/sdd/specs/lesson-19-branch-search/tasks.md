# 任务清单：lesson-19-branch-search

状态：已验证

## 规格与计划

- [x] 确认需求、非目标和验收标准。
- [x] 记录 Lesson 05 唯一父课和确定性环境边界。

## 实现

- [x] 建立 Lesson 05 独立快照。
- [x] 实现有预算的分支搜索、快照和回退。
- [x] 连接确定性任务契约/goal checker 与 CLI。
- [x] 补充课程文档和离线测试。

## 验证

- [x] 运行课程离线测试。
- [x] 验证失败分支回退、预算耗尽和成功验收。
- [x] 检查启动脚本、忽略规则和课程文档。
- [x] 记录结果。

## 验证记录

- 命令：`PYTHONPATH=. python -m unittest discover -s tests -v`
- 结果：31 项继承及新增离线测试通过。
- 命令：`bash -n run.sh`、`test -x run.sh`、`git diff --check`
- 结果：启动脚本语法、可执行权限和补丁格式检查通过。
- 行为：express 分支进入死路后恢复 depot，regional/last_mile 到达 customer；预算不足不报告成功。
- 环境：课程无模型调用，run.sh 不读取共享密钥配置。