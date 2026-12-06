from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage

from langgraph.graph import StateGraph, MessagesState, START
from langgraph.prebuilt import ToolNode, tools_condition

load_dotenv()


# 1. Define tools

@tool
def search_hr_policy(query: str) -> str:
    """Search HR policies for leave rules and approval procedures."""
    print(f"[TOOL] search_hr_policy: {query}")

    return (
        "Employees must obtain manager approval before "
        "taking planned leave. Leave requests should be "
        "submitted at least 3 working days in advance."
    )


@tool
def get_my_leave_balance() -> int:
    """Get the current employee's remaining leave balance."""
    print("[TOOL] get_my_leave_balance")

    return 7


# 2. Register tools

tools = [
    search_hr_policy,
    get_my_leave_balance
]


# 3. Initialize LLM and bind tools

llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0
)

llm_with_tools = llm.bind_tools(tools)


# 4. Define agent node

def agent_node(state: MessagesState):

    response = llm_with_tools.invoke(
        state["messages"]
    )

    return {"messages": [response]}


# 5. Build graph

builder = StateGraph(MessagesState)

builder.add_node("agent", agent_node)
builder.add_node("tools", ToolNode(tools))

builder.add_edge(START, "agent")

builder.add_conditional_edges(
    "agent",
    tools_condition
)

builder.add_edge("tools", "agent")


# 6. Compile graph

graph = builder.compile()


# 7. Execute agent

if __name__ == "__main__":

    while True:

        question = input("\nAsk HR: ")

        if question.lower() == "exit":
            break

        result = graph.invoke(
            {
                "messages": [
                    SystemMessage(
                        content=(
                            "You are an HR assistant. "
                            "Use available tools for policy "
                            "and leave balance information. "
                            "Do not invent policy rules."
                        )
                    ),
                    HumanMessage(content=question)
                ]
            },
            config={"recursion_limit": 10}
        )

        print("\nAnswer:")
        print(result["messages"][-1].content)