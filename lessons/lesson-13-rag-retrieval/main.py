import logging
import os
import sys
from pathlib import Path

from app.config import ConfigurationError, Settings
from app.console import configure_logging
from app.context import ContextBuilder
from app.model import ModelAPIError, ModelClient
from app.retrieval import KeywordRetriever, RetrievalError

CUSTOMER_SUPPORT_INSTRUCTIONS = (
    "You are a helpful customer support assistant. "
    "Answer clearly and do not invent product facts. "
    "Each response must be written in Chinese and contain more than 100 Chinese characters."
)


def main() -> int:
    """检索共享客服资料并使用其回答一条用户问题。

    Returns:
        成功时返回 0，输入或配置错误时返回 2，检索或模型失败时返回 1。
    """
    configure_logging(os.environ.get("LLM_LOG_LEVEL", "INFO").upper())
    try:
        settings = Settings.from_env()
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2

    query = input("Question: ").strip()
    if not query:
        print("Please enter a question.", file=sys.stderr)
        return 2

    knowledge_path = Path(__file__).resolve().parent / "app" / "retrieval" / "knowledge_base.json"
    try:
        retriever = KeywordRetriever.from_json(knowledge_path, top_k=2)
        retrieved_documents = retriever.search(query, secret=settings.api_key)
    except RetrievalError as error:
        print(f"Could not prepare request context: {error}", file=sys.stderr)
        return 1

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
            + retrieved_context
        ),
    )
    messages = context_builder.build_messages(query)

    try:
        answer = ModelClient(settings).complete(messages)
    except ModelAPIError as error:
        print(f"Model request failed: {error}", file=sys.stderr)
        return 1

    print(f"Assistant: {answer}")
    if retrieved_documents:
        sources = ", ".join(document.source for document in retrieved_documents)
        print(f"Sources: {sources}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())