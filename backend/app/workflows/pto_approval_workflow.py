from typing import TypedDict, Literal

from pydantic import BaseModel, ConfigDict

from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from typing import NotRequired


class ApprovalState(TypedDict):

    request_id: str
    employee_id: str
    requested_days: int
    start_date: str

    status: Literal[
        "DRAFT",
        "WAITING_FOR_HUMAN",
        "APPROVED",
        "REJECTED"
    ]


    reviewer_id: str | None
    decision_comments: str | None
    validation_summary: NotRequired[dict]


class ApprovalDecision(BaseModel):

    model_config = ConfigDict(strict=True)

    approved: bool
    reviewer_id: str
    comments: str = ""


def prepare_request(state: ApprovalState):

    print("[WORKFLOW] Prepare leave request")

    return {
        "status": "WAITING_FOR_HUMAN"
    }


def human_approval(state: ApprovalState):

    decision = interrupt({
        "type": "LEAVE_APPROVAL_REQUIRED",
        "request_id": state["request_id"],
        "employee_id": state["employee_id"],
        "requested_days": state["requested_days"],
        "start_date": state["start_date"],
        "message": "Manager review required."
    })

    validated = ApprovalDecision.model_validate(
        decision
    )

    return {
        "status": (
            "APPROVED"
            if validated.approved
            else "REJECTED"
        ),
        "reviewer_id": validated.reviewer_id,
        "decision_comments": validated.comments
    }


builder = StateGraph(ApprovalState)

builder.add_node(
    "prepare_request",
    prepare_request
)

builder.add_node(
    "human_approval",
    human_approval
)

builder.add_edge(START, "prepare_request")

builder.add_edge(
    "prepare_request",
    "human_approval"
)

builder.add_edge("human_approval", END)

def create_graph(checkpointer):

    return builder.compile(
        checkpointer=checkpointer
    )