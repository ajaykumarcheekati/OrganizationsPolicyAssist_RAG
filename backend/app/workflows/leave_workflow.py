
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

from pathlib import Path

from app.tools.leave_eligibility import check_leave_eligibility


# Shared workflow state
class LeaveState(TypedDict, total=False):
    employee_id: str
    requested_days: int
    eligibility: dict
    status: str
    message: str


# Node 1: Check employee eligibility
def check_eligibility(state: LeaveState):
    result = check_leave_eligibility(
        state["employee_id"],
        state["requested_days"]
    )

    return {"eligibility": result}


# Conditional routing
def route_eligibility(state: LeaveState):
    if state["eligibility"].get("eligible"):
        return "eligible"

    return "ineligible"


# Node 2: Prepare request for approval
def prepare_approval(state: LeaveState):
    return {
        "status": "PENDING_APPROVAL",
        "message": (
            "Employee has sufficient PTO balance. "
            "Policy conditions must still be checked "
            "before the request can be approved."
        )
    }


# Node 3: Reject ineligible request
def reject_request(state: LeaveState):
    return {
        "status": "INELIGIBLE",
        "message": state["eligibility"]["reason"]
    }


# Build graph
builder = StateGraph(LeaveState)

builder.add_node("check_eligibility", check_eligibility)
builder.add_node("prepare_approval", prepare_approval)
builder.add_node("reject_request", reject_request)

builder.add_edge(START, "check_eligibility")

builder.add_conditional_edges(
    "check_eligibility",
    route_eligibility,
    {
        "eligible": "prepare_approval",
        "ineligible": "reject_request"
    }
)

builder.add_edge("prepare_approval", END)
builder.add_edge("reject_request", END)

graph = builder.compile()


if __name__ == "__main__":
    for employee_id in ["E101", "E102", "E999"]:
        result = graph.invoke({
            "employee_id": employee_id,
            "requested_days": 5
        })

        print(
            employee_id,
            result["status"],
            result["message"]
        )
