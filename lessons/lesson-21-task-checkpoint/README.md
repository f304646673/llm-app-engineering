# Lesson 21：长任务暂停与恢复

## 需求引子

Lesson 06 能在一次进程内规划、执行工具并根据观察修订计划。长任务遇到终端关闭或需要人工暂停时，内存中的计划和已完成步骤会丢失；重新执行可能再次调用已成功工具。

## 核心原理

```mermaid
flowchart TD
    task["新任务 + task_id"] --> start["原子创建 running checkpoint"]
    start --> model["Lesson 06 规划循环请求模型"]
    model --> tool["执行一个白名单工具"]
    tool --> observe["观察进入下一轮消息与执行轨迹"]
    observe --> commit["原子提交 checkpoint"]
    commit --> pause{"需要暂停？"}
    pause -->|"是"| stop["进程暂停/退出"]
    pause -->|"否"| model
    stop --> resume["新进程用 task_id 加载快照"]
    resume --> model
    model --> final["final 响应"]
    final --> completed["保存 completed，拒绝再次恢复"]
```

checkpoint 保存当前任务消息、计划、成功工具执行、观察和模型步数。工具观察先进入上下文并成功落盘，循环才会请求下一个模型动作；恢复从已提交消息继续。这样可避免重放已经 checkpoint 的工具步骤，但无法把外部工具副作用和本地文件写入组成一个跨系统事务。

## 模块边界

- `app/checkpoint/store.py`：严格校验任务状态、读写 JSON、同目录临时文件原子替换。
- `app/planning/engine.py`：在规划循环的真实决策边界恢复/保存状态，支持测试指定的暂停点。
- `main.py`：为新任务显示 task ID，支持 `--resume TASK_ID`；`--demo-checkpoint` 重现进程重启。
- `tests/test_checkpoint.py`：用 fake model 与计数工具验证观察恢复、终态拒绝和不重复执行。

## 运行和测试

无凭据演示：

```bash
cd lessons/lesson-21-task-checkpoint
./run.sh --demo-checkpoint
```

完整模型流程需要仓库根目录 `.local/.env` 中的 `LLM_API_KEY` 和 `LLM_MODEL`，配置说明见根目录 [README](../../README.md)：

```bash
cd lessons/lesson-21-task-checkpoint
./run.sh
```

在 `Task >` 提示处输入要执行的具体任务，例如：

```text
Find shipping status for ORD-1001
```

程序会为任务生成并显示 task ID；后续可用同一 ID 运行上面的 `--resume` 命令。

对话中提交任务后，程序显示 `Checkpoint task ID: ...`。进程意外退出或需要暂停后，用原 task ID 启动：

```bash
cd lessons/lesson-21-task-checkpoint
./run.sh --resume TASK_ID
```

离线测试不需要 API Key：

```bash
cd lessons/lesson-21-task-checkpoint
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互与预期结果

`./run.sh --demo-checkpoint` 运行固定本地任务，输出会包含：

```text
[流程] 已提交 checkpoint task_id=demo-delivery-1001，已完成工具数=1
Paused after successful tool; task_id=demo-delivery-1001
Saved observations: 1
Restarting Agent and resuming from the saved checkpoint.
[流程] 已恢复 checkpoint task_id=demo-delivery-1001
[LLM上下文] 第 2 次 LLM 上下文消息[...] role=user content="Tool result for lookup_order: ..."
Final summary: The parcel is in transit.
Tool execution count: 1
Checkpoint status: completed
```

示例通过临时目录模拟重启，不调用模型 API。验收重点是观察进入恢复后的下一次真实模型上下文、工具执行总数仍为 1，最终状态变为 completed。真实交互中 task ID 是随机值；正常任务每次工具成功并纳入消息后都会落盘，恢复命令使用启动时显示的同一 ID。

## 课程演进

唯一代码起点是 Lesson 06：本课保留其上下文预算、计划修订、工具白名单、模型客户端及过程日志，并新增跨进程任务快照。相同场景下，父课要求任务在当前进程完成，本课在工具成功后可以重启并从实际观察继续。Lesson 16 的任务契约可为 task ID 和目标提供接口参考；checkpoint 保存当前执行进度，Lesson 20 的经验记忆则复用跨任务的成功做法。当前快照聚焦单个任务的执行状态，后续 Lesson 22 将展示如何拆分任务并合并多个角色的结果。checkpoint 仍受单机文件和外部副作用非事务性限制。

## 非目标

不保存跨任务可复用经验，不实现分布式同步或外部系统 exactly-once，也不把 completed 任务重新打开。checkpoint 只能防止重复执行已成功提交的步骤；工具成功但进程在文件提交前崩溃时，仍可能需要人工核对或由工具本身实现幂等。
