# Lesson 02：结构化输出与验证

## 需求引子

Lesson 01 已能把角色指令、背景和用户输入发给模型，但模型返回的是任意文本。客服程序若要稳定展示分类和摘要，就需要一个可解析、可验证的响应契约。

## 核心原理

```mermaid
flowchart TD
    input["用户输入"] --> context["Lesson 01 ContextBuilder\n角色、背景、JSON 输出要求"]
    context --> model["Lesson 01 ModelClient"]
    model --> raw["模型文本响应"]
    raw --> parser["新增 Output parser\nJSON 解析与字段验证"]
    parser --> valid{"契约有效？"}
    valid -- "是" --> display["展示 category、summary、sources"]
    valid -- "否" --> error["报告校验错误并以失败状态退出"]
```

响应必须恰有 `category`、`summary`、`sources` 三个字段；前两者是非空字符串，`sources` 是字符串数组。本课没有外部资料，因此示例允许 `sources` 为空数组。

## 代码起点与增量

唯一代码父课是 Lesson 01。保留其配置、ContextBuilder、ModelClient 和实时流程日志，只新增 `app/output/` 解析模型响应，并在 `main.py` 增加格式要求与校验后的字段展示。本课不包含 Session、Memory、RAG、工具调用或多轮历史；这些不是结构化输出的前置条件。

主要模块：

- `app/context/`、`app/model/`、`app/console.py`：从 Lesson 01 延续。
- `app/output/parser.py`：解析 JSON，校验字段集合、类型和非空约束。
- `main.py`：发送一次请求，成功时展示验证后的字段，失败时返回非零状态。
- `tests/`：保留父课 Context/ModelClient 测试，增加 parser 和入口集成测试。

## 运行和测试

在仓库根目录 `.local/.env` 配置模型参数：

```dotenv
LLM_API_KEY=your-api-key
LLM_MODEL=your-model-name
```

从仓库根目录运行：

```bash
cd lessons/lesson-02-structured-output
python -m venv .venv
./run.sh
```

示例交互：

```text
You: I received the wrong color in my order. What should I do?
Category: support
Summary: The customer received an incorrect item color and wants help resolving the issue.
Sources: None
```

模型措辞会变化；稳定的验收点是程序只在响应符合 JSON 契约时展示字段。无效 JSON 会显示 `Invalid structured response` 并以失败状态退出，不会被当作有效结果。

离线测试不需要 API Key：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 课程递进

Lesson 01 的相同场景会直接展示模型自由文本；Lesson 02 保留同一 Context 与模型接口，只增加可检查的输出数据契约。下一课 Lesson 03 将消费结构化动作请求，让程序调用一个明确的本地工具；本课本身不执行工具，也不保存会话历史。

## 流程日志与边界

ModelClient 在请求前以青色 `[LLM上下文]` 显示实际 `role/content` 消息，在响应返回后以绿色 `[LLM响应]` 立即显示归一文本；parser 随后验证同一份文本。其他执行事件使用洋红色 `[流程]`。所有事件逐条刷新，重定向时保留标签但不含 ANSI；凭据不得进入输出。解析器不修复 Markdown fence、截断 JSON 或错误字段，也不依赖供应商专用 JSON 模式。