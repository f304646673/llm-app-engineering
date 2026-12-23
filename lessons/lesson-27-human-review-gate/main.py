import json
import sys

from app.config import ConfigurationError, Settings
from app.context import ContextBuilder
from app.console import configure_logging, print_process
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError
from app.review import HumanReviewGate, ReviewError
from app.tools import (
    ToolCallRejected,
    ToolExecutionError,
    ToolProtocolError,
    ToolRegistry,
    complete_with_one_tool,
)


class _DemoModelClient:
    """按顺序返回固定动作的离线演示客户端。"""

    def __init__(self, responses):
        """保存本次演示所需的模型响应。

        Args:
            responses: 按调用顺序返回的 JSON 文本列表。
        """
        self.responses = list(responses)

    def complete(self, messages):
        """返回下一条固定响应。

        Args:
            messages: 当前模型上下文。

        Returns:
            下一条预设 JSON 响应。
        """
        del messages
        return self.responses.pop(0)


class _CountingToolRegistry(ToolRegistry):
    """记录 demo 中真实进入注册表的工具调用次数。"""

    def __init__(self):
        """初始化父类工具和调用计数。"""
        super().__init__()
        self.execution_count = 0

    def execute(self, name, arguments):
        """计数并执行已注册的工具。

        Args:
            name: 工具名称。
            arguments: 工具参数。

        Returns:
            工具结果。
        """
        self.execution_count += 1
        return super().execute(name, arguments)


def _interactive_reviewer(gate):
    """创建当前请求使用的交互式工具审核回调。

    Args:
        gate: 校验审核决定和修改参数的门控对象。

    Returns:
        展示提案并返回审核后调用或拒绝标记的回调。
    """
    def review(request):
        """提示用户审核工具名与参数。

        Args:
            request: 模型提出的工具调用。

        Returns:
            批准或修改后的工具调用；拒绝时返回 None。
        """
        print_process(
            "人工审核待决 name="
            f"{request.name} arguments="
            f"{json.dumps(request.arguments, ensure_ascii=False, sort_keys=True)}"
        )
        decision = input("Review [approve/modify/reject]: ").strip().lower()
        modified_arguments = None
        if decision == "modify":
            raw_arguments = input("Modified arguments as JSON object: ")
            try:
                modified_arguments = json.loads(raw_arguments)
            except json.JSONDecodeError as error:
                raise ReviewError("modified arguments must be valid JSON") from error
        reviewed = gate.decide(request, decision, modified_arguments)
        print_process(f"人工审核决定 decision={decision}")
        if reviewed is None:
            print_process("工具调用已拒绝；未执行工具。")
        else:
            print_process(
                "工具调用已批准 name="
                f"{reviewed.name} arguments="
                f"{json.dumps(reviewed.arguments, ensure_ascii=False, sort_keys=True)}"
            )
        return reviewed

    return review


def _tool_call(order_id):
    """返回演示用的订单查询工具请求。

    Args:
        order_id: 演示订单编号。

    Returns:
        可被 Lesson 03 动作解析器识别的 JSON 文本。
    """
    return json.dumps(
        {
            "type": "tool_call",
            "name": "lookup_order",
            "arguments": {"order_id": order_id},
        }
    )


def _demo_reviewer(gate, decision, modified_arguments=None):
    """为离线演示构造确定性审核回调。

    Args:
        gate: 工具审核门。
        decision: approve、modify 或 reject。
        modified_arguments: modify 场景下审核后的工具参数。

    Returns:
        输出提案并返回固定决定的回调。
    """
    def review(request):
        """显示工具提案并应用指定审核结果。

        Args:
            request: 模型提出的工具调用。

        Returns:
            批准或修改后的调用；拒绝时返回 None。
        """
        print_process(
            "人工审核待决 name="
            f"{request.name} arguments="
            f"{json.dumps(request.arguments, ensure_ascii=False, sort_keys=True)}"
        )
        reviewed = gate.decide(request, decision, modified_arguments)
        print_process(f"人工审核决定 decision={decision}")
        return reviewed

    return review


def _run_demo():
    """用固定模型响应展示同一请求中的三种审核决定。

    Returns:
        三种审核路径均符合预期时返回 0，否则返回 1。
    """
    scenarios = (
        ("approve", "ORD-1001", "approve", None),
        ("modify", "ORD-1001", "modify", {"order_id": "ORD-1002"}),
        ("reject", "ORD-1001", "reject", None),
    )
    for label, proposed_id, decision, modified_arguments in scenarios:
        print(f"\n=== {label} ===")
        responses = [_tool_call(proposed_id)]
        if decision != "reject":
            responses.append(
                json.dumps(
                    {
                        "type": "final",
                        "category": "shipping",
                        "summary": "The reviewed order lookup is complete.",
                        "sources": ["lookup_order"],
                    }
                )
            )
        registry = _CountingToolRegistry()
        gate = HumanReviewGate()
        try:
            response, executions = complete_with_one_tool(
                _DemoModelClient(responses),
                [{"role": "user", "content": "Check order ORD-1001."}],
                registry,
                _demo_reviewer(gate, decision, modified_arguments),
            )
        except ToolCallRejected:
            response, executions = None, []
        print(f"Tool execution count: {registry.execution_count}")
        if response is not None:
            print(f"Summary: {response.summary}")
            print(f"Executed arguments: {executions[0].result['order_id']}")
        if registry.execution_count != (0 if decision == "reject" else 1):
            return 1
        if decision == "modify" and executions[0].result["order_id"] != "ORD-1002":
            return 1
    return 0


def main(argv=None):
    """运行单个客服请求，并在人审批准后才执行工具。

    Args:
        argv: 命令行参数；仅支持离线 `--demo`。

    Returns:
        成功或用户拒绝时返回 0，配置/输入错误返回 2，流程失败返回 1。
    """
    arguments = list(argv or [])
    if arguments not in ([], ["--demo"]):
        print("Usage: ./run.sh [--demo]", file=sys.stderr)
        return 2
    if arguments == ["--demo"]:
        configure_logging()
        return _run_demo()

    configure_logging()
    try:
        settings = Settings.from_env()
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2

    user_input = input("You: ").strip()
    if not user_input:
        print("Please enter a message.", file=sys.stderr)
        return 2
    registry = ToolRegistry(secret=settings.api_key)
    context_builder = ContextBuilder(
        instructions=(
            "Answer the user using available tools. When order data is required, "
            "return exactly one JSON object in this shape: "
            '{"type":"tool_call","name":"lookup_order",'
            '"arguments":{"order_id":"ORD-1234"}}. Otherwise return a final JSON '
            "object with exactly these fields: type=final, category, summary, and "
            "sources. After one tool result, return a final response; do not request "
            "another tool."
        ),
        background=registry.descriptions(),
    )
    try:
        response, _ = complete_with_one_tool(
            ModelClient(settings),
            context_builder.build_messages(user_input),
            registry,
            _interactive_reviewer(HumanReviewGate()),
        )
    except ToolCallRejected:
        return 0
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1
    except (OutputValidationError, ToolProtocolError, ToolExecutionError, ReviewError) as error:
        print(f"Invalid model action or review: {error}", file=sys.stderr)
        return 1

    print(f"Category: {response.category}")
    print(f"Summary: {response.summary}")
    print(f"Sources: {', '.join(response.sources) if response.sources else 'None'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))