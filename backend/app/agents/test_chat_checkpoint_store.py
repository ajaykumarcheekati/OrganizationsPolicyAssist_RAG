import asyncio

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END, START, MessagesState, StateGraph

from app.agents.chat_checkpoint_store import get_chat_checkpointer


def _build_graph(checkpointer):
    def respond(state: MessagesState):
        latest_question = next(
            message.content
            for message in reversed(state["messages"])
            if isinstance(message, HumanMessage)
        )
        return {
            "messages": [
                AIMessage(content=f"Received: {latest_question}")
            ]
        }

    builder = StateGraph(MessagesState)
    builder.add_node("respond", respond)
    builder.add_edge(START, "respond")
    builder.add_edge("respond", END)
    return builder.compile(checkpointer=checkpointer)


def test_checkpointed_conversation_resumes_after_reopening_store(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setenv(
        "CHAT_CHECKPOINT_DB_PATH",
        str(tmp_path / "conversations.db"),
    )
    config = {
        "configurable": {
            "thread_id": "employee-thread",
        }
    }

    async def run_conversation():
        async with get_chat_checkpointer() as checkpointer:
            first_graph = _build_graph(checkpointer)
            await first_graph.ainvoke(
                {"messages": [HumanMessage(content="Can I take PTO?")]},
                config=config,
            )

        async with get_chat_checkpointer() as checkpointer:
            resumed_graph = _build_graph(checkpointer)
            snapshot = await resumed_graph.aget_state(config)

            assert (
                snapshot.values["messages"][0].content
                == "Can I take PTO?"
            )

            return await resumed_graph.ainvoke(
                {
                    "messages": [
                        HumanMessage(content="What about three days?")
                    ]
                },
                config=config,
            )

    result = asyncio.run(run_conversation())

    assert [
        message.content
        for message in result["messages"]
        if isinstance(message, HumanMessage)
    ] == ["Can I take PTO?", "What about three days?"]
