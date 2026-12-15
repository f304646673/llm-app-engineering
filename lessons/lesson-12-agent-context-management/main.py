import json
import logging
import os
import sys
from pathlib import Path

from app.config import ConfigurationError, Settings
from app.context import ContextBudgetError, ContextBuilder
from app.loop import AgentLoop, ToolLoopError
from app.memory import (
    LongTermMemoryStore,
    MemoryStorageError,
    ShortTermMemoryStore,
)
from app.model import ModelAPIError, ModelClient
from app.output import OutputValidationError
from app.planning import PlanningAgent, PlanningLoopError, PlanningProtocolError
from app.retrieval import KeywordRetriever, RetrievalError
from app.session import SessionStore
from app.tools import (
    ToolProtocolError,
    ToolRegistry,
    ToolExecutionError,
)
from app.workflow import MissingOrderResultError, RefundWorkflow, WorkflowTransitionError

CUSTOMER_SUPPORT_INSTRUCTIONS = (
    "You are a helpful customer support assistant. "
    "Answer clearly and do not invent product facts. "
    "Each response must be written in Chinese and contain more than 100 Chinese characters. "
    'Return only a JSON object with exactly these fields: "category" (non-empty string), '
    '"summary" (non-empty string), and "sources" (array of source ID strings). '
    "Use only source IDs included in the provided product information; use an empty array when none apply. "
    "If order data is required, return one JSON tool request with type=tool_call, "
    'name="lookup_order", and arguments containing order_id. After receiving the tool result, '
    'return a final JSON object with type="final" and the three response fields. You may request '
    "lookup_shipment after lookup_order when tracking information is needed; base each next action on the previous tool result. "
    "The application allows at most 3 model steps, including the final response."
)

PLANNING_INSTRUCTIONS = (
    "You are a customer-support Agent that completes the user's task using available tools. "
    "For every next action, return only a JSON plan object with type=plan, a non-empty goal, "
    'and steps containing description, tool, and arguments. Put the next action first; '
    "the application executes only the first step, then you must revise the plan using the "
    "tool observation. When the task is complete, return a final JSON object with type=final, "
    'category, summary, and sources. Cite each tool used in sources. Never invent tool results. '
    "Available tools:\n"
)


def main() -> int:
    """交互管理多个 Session，并在选中的会话中调用客服模型。

    Returns:
        正常退出时返回 0，配置或初始用户标识错误时返回 2。
    """
    logging.basicConfig(
        level=os.environ.get("LLM_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        settings = Settings.from_env()
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2

    user_id = input("User ID: ").strip()
    if not user_id:
        print("Please enter a user ID.", file=sys.stderr)
        return 2

    store = SessionStore()
    memory = ShortTermMemoryStore(max_turns=5)
    long_term_memory = LongTermMemoryStore(
        Path(__file__).resolve().parent / ".local" / "long_term_memory.json"
    )
    tool_registry = ToolRegistry()
    agent_loop = AgentLoop(max_steps=3)
    try:
        context_budget = int(os.environ.get("AGENT_CONTEXT_MAX_CHARS", "8192"))
        planning_agent = PlanningAgent(max_steps=6, context_budget=context_budget)
    except ValueError as error:
        print(f"Invalid agent context budget: {error}", file=sys.stderr)
        return 2
    refund_workflow = RefundWorkflow(max_steps=3)
    retriever = KeywordRetriever.from_json(
        Path(__file__).resolve().parent / "app" / "retrieval" / "knowledge_base.json",
        top_k=2,
    )
    logger = logging.getLogger(__name__)
    active_session = store.create(user_id)
    print(f"Created Session: {active_session.session_id}")
    logger.info("Session 已创建 session_id=%s", active_session.session_id)

    try:
        while True:
            try:
                prompt = (
                    active_session.session_id if active_session else "no session"
                )
                command = input(f"[{prompt}] > ").strip()
            except EOFError:
                break

            if command == "/quit":
                break
            if command == "/new":
                active_session = store.create(user_id)
                print(f"Created Session: {active_session.session_id}")
                logger.info("Session 已创建 session_id=%s", active_session.session_id)
                continue
            if command == "/list":
                print("Active Sessions:")
                for session in store.active_for_user(user_id):
                    marker = " (current)" if active_session == session else ""
                    print(f"  {session.session_id}{marker}")
                continue
            if command.startswith("/use "):
                session_id = command[5:].strip()
                selected_session = store.get(session_id)
                if (
                    selected_session is None
                    or selected_session.user_id != user_id
                    or not selected_session.is_active
                ):
                    print(f"No active Session found: {session_id}", file=sys.stderr)
                    continue
                active_session = selected_session
                print(f"Using Session: {active_session.session_id}")
                continue
            if command == "/close":
                if active_session is None:
                    print("No Session selected. Use /new or /use <session_id>.")
                    continue
                closed_session_id = active_session.session_id
                store.close(closed_session_id)
                memory.clear(closed_session_id)
                active_session = None
                print(f"Closed Session: {closed_session_id}")
                logger.info("Session 已关闭 session_id=%s", closed_session_id)
                continue
            if command == "/memory":
                try:
                    facts = long_term_memory.get_facts(user_id)
                except MemoryStorageError as error:
                    print(f"Memory storage failed: {error}", file=sys.stderr)
                    continue
                if not facts:
                    print("No saved facts.")
                else:
                    print("Saved facts:")
                    for index, fact in enumerate(facts, start=1):
                        print(f"  {index}. {fact}")
                continue
            if command.startswith("/remember"):
                fact = command[len("/remember") :].strip()
                try:
                    long_term_memory.remember(user_id, fact)
                except (MemoryStorageError, ValueError) as error:
                    print(f"Could not save fact: {error}", file=sys.stderr)
                    continue
                print("Saved fact.")
                continue
            if command.startswith("/forget"):
                try:
                    index = int(command[len("/forget") :].strip())
                    forgotten = long_term_memory.forget(user_id, index)
                except ValueError as error:
                    print(f"Could not forget fact: {error}", file=sys.stderr)
                    continue
                except (MemoryStorageError, IndexError) as error:
                    print(f"Could not forget fact: {error}", file=sys.stderr)
                    continue
                print(f"Forgot fact: {forgotten}")
                continue
            if command == "/context-budget" or command.startswith("/context-budget "):
                budget_arguments = command.split()
                if len(budget_arguments) == 1:
                    print(
                        f"Agent context budget: {planning_agent.context_budget} characters."
                    )
                elif len(budget_arguments) != 2:
                    print(
                        "Usage: /context-budget [positive_integer]",
                        file=sys.stderr,
                    )
                else:
                    try:
                        new_budget = int(budget_arguments[1])
                        planning_agent.set_context_budget(new_budget)
                        os.environ["AGENT_CONTEXT_MAX_CHARS"] = str(new_budget)
                    except ValueError:
                        print(
                            "Invalid context budget. Usage: "
                            "/context-budget [positive_integer]",
                            file=sys.stderr,
                        )
                    else:
                        print(
                            f"Agent context budget set to {new_budget} characters."
                        )
                continue
            if command.startswith("/refund"):
                parts = command.split()
                if (
                    len(parts) != 3
                    or parts[0] != "/refund"
                    or parts[2].lower() not in {"yes", "no"}
                ):
                    print("Usage: /refund <order_id> <yes|no>")
                    continue
                if active_session is None:
                    print("No Session selected. Use /new or /use <session_id>.")
                    continue
                order_id, unused_answer = parts[1], parts[2].lower()
                try:
                    decision = refund_workflow.run(
                        ModelClient(settings),
                        tool_registry,
                        order_id,
                        item_unused=unused_answer == "yes",
                    )
                except (
                    ModelAPIError,
                    OutputValidationError,
                    ToolProtocolError,
                    ToolExecutionError,
                    ToolLoopError,
                    MissingOrderResultError,
                    WorkflowTransitionError,
                ) as error:
                    print(f"Refund workflow failed: {error}", file=sys.stderr)
                    continue
                state_path = " -> ".join(
                    state.value for state in decision.state_history
                )
                status = "APPROVED" if decision.approved else "REJECTED"
                print(f"Workflow: {state_path}")
                print(f"Refund decision: {status}")
                print(f"Reason: {decision.reason}")
                print(f"Investigation model steps: {decision.model_steps}")
                memory.append_turn(
                    active_session.session_id,
                    command,
                    f"Refund {status.lower()}: {decision.reason}",
                )
                continue
            if command == "/plan" or command.startswith("/plan "):
                task = command[len("/plan") :].strip()
                if not task:
                    print("Usage: /plan <task>")
                    continue
                if active_session is None:
                    print("No Session selected. Use /new or /use <session_id>.")
                    continue
                try:
                    context_builder = ContextBuilder(
                        instructions=PLANNING_INSTRUCTIONS,
                        background=tool_registry.descriptions(),
                    )
                    base_messages = context_builder.build_messages(task)
                    messages = [
                        base_messages[0],
                        *memory.get_history(active_session.session_id),
                        base_messages[1],
                    ]
                    planning_result = planning_agent.run(
                        ModelClient(settings), messages, tool_registry
                    )
                except ModelAPIError as error:
                    print(f"Model request failed: {error}", file=sys.stderr)
                    continue
                except (
                    ContextBudgetError,
                    OutputValidationError,
                    PlanningLoopError,
                    PlanningProtocolError,
                    ToolExecutionError,
                    ToolProtocolError,
                ) as error:
                    print(f"Agent planning failed: {error}", file=sys.stderr)
                    continue

                print(f"Agent planning steps: {planning_result.model_steps}")
                print(
                    "Context compression: "
                    f"{planning_result.context_compressions} time(s), "
                    f"{planning_result.characters_before} -> "
                    f"{planning_result.characters_after} characters"
                )
                print(f"Summary: {planning_result.response.summary}")
                print(
                    "Sources: "
                    + (
                        ", ".join(planning_result.response.sources)
                        if planning_result.response.sources
                        else "None"
                    )
                )
                memory.append_turn(
                    active_session.session_id,
                    command,
                    planning_result.response.summary,
                )
                continue
            if command.startswith("/"):
                print(
                    "Commands: /new, /list, /use <session_id>, /close, "
                    "/remember <fact>, /memory, /forget <index>, "
                    "/context-budget [positive_integer], "
                    "/refund <order_id> <yes|no>, /plan <task>, /quit"
                )
                continue
            if not command:
                continue
            if active_session is None:
                print("No Session selected. Use /new or /use <session_id>.")
                continue

            try:
                facts = long_term_memory.get_facts(user_id)
                retrieved_documents = retriever.search(command)
                user_facts = ""
                if facts:
                    user_facts = "\nUser facts:\n" + "\n".join(
                        f"- {fact}" for fact in facts
                    )
                retrieved_context = ""
                if retrieved_documents:
                    retrieved_context = "\nRetrieved product information:\n" + "\n".join(
                        f"[{document.source}] {document.text}"
                        for document in retrieved_documents
                    )
                context_builder = ContextBuilder(
                    instructions=CUSTOMER_SUPPORT_INSTRUCTIONS,
                    background=(
                        "Support hours are Monday to Friday, 9 AM to 5 PM."
                        + user_facts
                        + retrieved_context
                        + "\n"
                        + tool_registry.descriptions()
                    ),
                )
                base_messages = context_builder.build_messages(command)
                messages = [
                    base_messages[0],
                    *memory.get_history(active_session.session_id),
                    base_messages[1],
                ]
                logger.info(
                    "Session 发起 LLM 请求 session_id=%s",
                    active_session.session_id,
                )
                run_result = agent_loop.run(
                    ModelClient(settings), messages, tool_registry
                )
                response = run_result.response
            except (MemoryStorageError, RetrievalError) as error:
                print(f"Could not prepare request context: {error}", file=sys.stderr)
                continue
            except ModelAPIError as error:
                logger.error(
                    "Session 的 LLM 请求失败 session_id=%s error_type=%s",
                    active_session.session_id,
                    type(error).__name__,
                )
                print(f"Model request failed: {error}", file=sys.stderr)
                continue
            except (
                OutputValidationError,
                ToolProtocolError,
                ToolExecutionError,
                ToolLoopError,
            ) as error:
                print(f"Invalid structured response: {error}", file=sys.stderr)
                continue

            print(f"Agent steps: {run_result.model_steps}")

            print(f"Category: {response.category}")
            print(f"Summary: {response.summary}")
            print(f"Sources: {', '.join(response.sources) if response.sources else 'None'}")
            memory.append_turn(
                active_session.session_id, command, response.summary
            )
    except KeyboardInterrupt:
        print("\nInterrupted; closing active Sessions.")
    finally:
        for session in store.active_for_user(user_id):
            store.close(session.session_id)
            memory.clear(session.session_id)
            logger.info("Session 已关闭 session_id=%s", session.session_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())