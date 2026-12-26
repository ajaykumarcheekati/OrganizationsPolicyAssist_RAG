from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agents.conversation_memory import (
    conversation_context,
    conversation_thread_id,
    recent_messages,
    reset_request_state,
)


def test_conversation_threads_are_isolated_by_employee_and_conversation():
    first = conversation_thread_id("E101", "conversation-1")

    assert first != conversation_thread_id("E102", "conversation-1")
    assert first != conversation_thread_id("E101", "conversation-2")
    assert first == conversation_thread_id("E101", "conversation-1")


def test_new_request_resets_previous_eligibility_assessment():
    state = {
        "available_days": 12,
        "balance_checked": True,
        "sufficient_balance": True,
        "policy_checked": True,
        "validation_attempts": 1,
        "validation_status": "NEEDS_REVIEW",
        "policy_check_required": True,
        "policy_evidence": [{"section": "Leave"}],
        "validation_reason": "Previously verified.",
    }
    state.update(reset_request_state())

    assert state == {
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


def test_recent_messages_keep_complete_turns_within_window():
    messages = []
    for turn in range(10):
        messages.extend([
            HumanMessage(content=f"Question {turn}"),
            AIMessage(content=f"Answer {turn}"),
            ToolMessage(
                content=f"Tool result {turn}",
                tool_call_id=f"call-{turn}",
            ),
        ])

    context = recent_messages(messages, max_turns=2)

    assert context[0].content == "Question 8"
    assert context[-1].content == "Tool result 9"
    assert len(context) == 6


def test_context_rewrites_follow_up_using_recent_human_and_assistant_turns():
    messages = [
        HumanMessage(content="Can I take five days of PTO?"),
        AIMessage(content="What dates are you considering?"),
        HumanMessage(content="Starting March 14."),
    ]

    assert conversation_context(
        messages,
    ) == (
        "Employee: Can I take five days of PTO?\n"
        "Assistant: What dates are you considering?"
    )
