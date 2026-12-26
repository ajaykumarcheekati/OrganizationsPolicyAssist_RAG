import hashlib
from collections.abc import Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.messages.utils import (
    count_tokens_approximately,
    trim_messages,
)


MAX_CONTEXT_TURNS = 8
MAX_CONTEXT_CHARS = 12_000
MAX_CONTEXT_TOKENS = 6_000


def conversation_thread_id(
    employee_id: str,
    conversation_id: str,
) -> str:
    identity = f"{employee_id}\0{conversation_id}".encode("utf-8")
    return hashlib.sha256(identity).hexdigest()


def reset_request_state() -> dict[str, object]:
    return {
        "available_days": None,
        "balance_checked": False,
        "sufficient_balance": None,
        "policy_checked": False,
        "validation_attempts": 0,
        "validation_status": "PENDING",
        "policy_check_required": False,
        "policy_evidence": [],
        "validation_reason": "",
    }


def recent_messages(
    messages: Sequence[BaseMessage],
    max_turns: int = MAX_CONTEXT_TURNS,
) -> list[BaseMessage]:
    human_indexes = [
        index
        for index, message in enumerate(messages)
        if isinstance(message, HumanMessage)
    ]

    if len(human_indexes) <= max_turns:
        window = messages
    else:
        window = messages[human_indexes[-max_turns]:]

    return trim_messages(
        window,
        max_tokens=MAX_CONTEXT_TOKENS,
        token_counter=count_tokens_approximately,
        strategy="last",
        start_on="human",
        include_system=False,
    )


def conversation_context(
    messages: Sequence[BaseMessage],
) -> str:
    history = recent_messages(messages)
    if history and isinstance(history[-1], HumanMessage):
        history = history[:-1]

    entries = []

    for message in history:
        if isinstance(message, HumanMessage):
            role = "Employee"
        elif isinstance(message, AIMessage) and not message.tool_calls:
            role = "Assistant"
        else:
            continue

        content = message.content
        if not isinstance(content, str) or not content.strip():
            continue

        entries.append((role, content.strip()))

    selected = []
    remaining_chars = MAX_CONTEXT_CHARS

    for role, content in reversed(entries[-(MAX_CONTEXT_TURNS * 2):]):
        if remaining_chars <= 0:
            break

        content = content[:remaining_chars]
        selected.append(f"{role}: {content}")
        remaining_chars -= len(content)

    return "\n".join(reversed(selected))
