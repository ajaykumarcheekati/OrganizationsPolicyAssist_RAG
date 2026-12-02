
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import MemorySaver

from app.tools.leave_eligibility import check_leave_eligibility


class LeaveState(TypedDict, total=False):
    employee_id: str
    requested_days: int
    eligibility: dict
    approval_decision: str
    status: str
    message: str


def check_eligibility(state: LeaveState):
    result = check_leave_eligibility(
        state["employee_id"],
        state["requested_days"]
    )
    return {"eligibility": result}


def route_eligibility(state: LeaveState):
    return (
        "eligible"
        if state["eligibility"].get("eligible")
        else "ineligible"
    )


def request_human_approval(state: LeaveState):
    decision = interrupt({
        "type": "LEAVE_APPROVAL",
        "employee_id": state["employee_id"],
        "requested_days": state["requested_days"],
        "available_days": state["eligibility"]["available_days"],
        "message": "Manager approval required."
    })

    approved = (
        isinstance(decision, dict)
        and decision.get("approved") is True
    )

    return {
        "approval_decision": (
            "APPROVED" if approved else "REJECTED"
        )
    }


def finalize_request(state: LeaveState):
    approved = state["approval_decision"] == "APPROVED"

    return {
        "status": "APPROVED" if approved else "REJECTED",
        "message": (
            "Leave approved by human reviewer."
            if approved
            else "Leave rejected by human reviewer."
        )
    }


def reject_ineligible(state: LeaveState):
    return {
        "status": "INELIGIBLE",
        "message": state["eligibility"]["reason"]
    }


builder = StateGraph(LeaveState)

builder.add_node("check_eligibility", check_eligibility)
builder.add_node("request_human_approval", request_human_approval)
builder.add_node("finalize_request", finalize_request)
builder.add_node("reject_ineligible", reject_ineligible)

builder.add_edge(START, "check_eligibility")

builder.add_conditional_edges(
    "check_eligibility",
    route_eligibility,
    {
        "eligible": "request_human_approval",
        "ineligible": "reject_ineligible"
    }
)

builder.add_edge("request_human_approval", "finalize_request")
builder.add_edge("finalize_request", END)
builder.add_edge("reject_ineligible", END)

graph = builder.compile(checkpointer=MemorySaver())

    
if __name__ == "__main__":
    test_cases = [
        ("E101", 5, True),
        ("E101", 5, False),
        ("E102", 5, True),
    ]

    for employee_id, days, approve in test_cases:
        thread_id = str(uuid4())
        config = {
            "configurable": {"thread_id": thread_id}
        }

        print(f"\nEmployee: {employee_id}")
        print(f"Requested days: {days}")

        result = graph.invoke(
            {
                "employee_id": employee_id,
                "requested_days": days
            },
            config=config
        )

        interrupts = result.get("__interrupt__", [])

        if interrupts:
            print("Status: WAITING_FOR_HUMAN")
            print("Approval requested:", interrupts[0].value)

            result = graph.invoke(
                Command(resume={"approved": approve}),
                config=config
            )

        print("Final status:", result["status"])
