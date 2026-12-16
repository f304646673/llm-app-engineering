# Lesson 17：工具发现与选择

## 需求引子

Lesson 03 把全部工具清单固定写入每次上下文。工具越多，模型越容易看到无关能力；本课先根据任务发现候选工具，再把候选交给已有单工具执行接口。

## 核心原理

```mermaid
flowchart TD
    task["用户任务/任务契约"] --> catalog["ToolCatalog 词项发现"]
    catalog --> candidates["当前任务候选工具"]
    candidates --> context["只将候选描述放入模型上下文"]
    context --> model["模型选择一个已发现工具或直接回答"]
    model --> registry["ToolRegistry 白名单和参数校验"]
    registry --> result["本地只读数据结果"]
    result --> final["结构化最终答复"]
```

目录发现回答“当前任务可能需要什么”；注册表仍回答“这个名称与参数能否执行”。候选仅由本地工具描述和任务词项决定，未发现工具无法绕过注册表。

## 模块边界

- `app/tools/catalog.py`：保存工具能力描述、参数提示和发现词项，按任务返回候选。
- `app/tools/registry.py`：执行已注册的订单、物流和退货政策只读工具。
- `app/tools/runner.py`、`app/tools/protocol.py`：延续 Lesson 03 的一次工具调用协议和执行后续答复。
- `main.py`：将任务候选集写进真实模型背景。

## 运行和测试

```bash
cd lessons/lesson-17-tool-discovery
./run.sh
```

真实模型调用需要根目录 `.local/.env` 中的 `LLM_API_KEY` 和 `LLM_MODEL`，配置步骤见仓库根目录 [README](../../README.md)。离线测试不需要 Key：

```bash
cd lessons/lesson-17-tool-discovery
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## 代表性交互与预期结果

输入物流任务：

```text
You: Check order shipping status for ORD-1001
[流程] 根据任务发现候选工具：['lookup_order', 'lookup_shipment']
[LLM上下文] ... Background: Available tool: lookup_order ... Available tool: lookup_shipment ...
```

输入退货规则任务时，候选会变为 `lookup_return_policy`；上下文不再含订单查询工具。无关问候不产生候选，模型仍可直接回答。候选匹配基于关键词，无法理解同义表达；稳定验收点是候选集和实际上下文变化，而非模型措辞。

本课代码起点是 Lesson 03。它承接一次工具调用的结构化协议和白名单执行，新增本地目录发现；Lesson 16 的任务文本仅作为输入契约参考。Lesson 03 每次展示固定工具，本课按任务缩小工具集，但本地描述仍是课程内约定。Lesson 18 会用 MCP 接入外部 Server 的工具目录和调用协议。

## 非目标

不使用 MCP、不接入网络工具服务、不实现通用规划循环，也不把关键词筛选视作语义检索。