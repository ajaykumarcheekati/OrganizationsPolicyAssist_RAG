from app.workflows.checkpoint_store import (
    list_workflow_requests
)

from app.security.authorization import (
    is_assigned_manager
)

from langgraph.types import Command

from app.security.authorization import (
    require_manager,
    authorize_approval
)

from app.workflows.workflow_locks import (
    get_request_lock
)
from datetime import date, datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException

from pydantic import BaseModel, Field, ConfigDict

from starlette.concurrency import run_in_threadpool

from app.security.dependencies import get_current_user

from app.security.authorization import (
    require_employee,
    authorize_request_access
)

from app.services.pto_validation_service import (
    validate_pto_submission
)

from app.workflows.checkpoint_store import (
    get_workflow_graph
)


router = APIRouter(
    prefix="/pto",
    tags=["PTO Workflow"]
)

class PTODecision(BaseModel):

    model_config = ConfigDict(extra="forbid")

    approved: bool = Field(strict=True)

    comments: str = Field(
        default="",
        max_length=1000
    )

class PTORequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    requested_days: int = Field(
        gt=0,
        strict=True
    )

    start_date: date


def workflow_config(request_id: str):

    return {
        "configurable": {
            "thread_id": request_id
        }
    }


def persist_request(initial_state: dict):

    with get_workflow_graph() as graph:

        graph.invoke(
            initial_state,
            config=workflow_config(
                initial_state["request_id"]
            )
        )

        snapshot = graph.get_state(
            workflow_config(
                initial_state["request_id"]
            )
        )

        return snapshot.values


@router.get("/requests")
def list_pto_requests(
    current_user: dict = Depends(get_current_user)
):
    role = current_user["role"]
    user_id = current_user["employee_id"]

    if role not in ("employee", "manager"):
        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )

    all_requests = list_workflow_requests()

    if role == "employee":

        authorized_requests = [
            request
            for request in all_requests
            if request["employee_id"] == user_id
        ]

    else:

        authorized_requests = [
            request
            for request in all_requests
            if is_assigned_manager(
                user_id,
                request["employee_id"]
            )
        ]

    return {
        "requests": authorized_requests,
        "total": len(authorized_requests)
    }

@router.post("/requests", status_code=201)
async def submit_pto_request(
    request: PTORequest,
    current_user: dict = Depends(get_current_user),
):

    require_employee(current_user)

    employee_id = current_user["employee_id"]

    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    validation = await validate_pto_submission(
        employee_id=employee_id,
        requested_days=request.requested_days,
        start_date=request.start_date,
        today=today
    )

    initial_state = {
        "request_id": str(uuid4()),
        "employee_id": employee_id,
        "requested_days": request.requested_days,
        "start_date": request.start_date.isoformat(),
        "status": "DRAFT",
        "reviewer_id": None,
        "decision_comments": None,
        "validation_summary": validation
    }

    return await run_in_threadpool(
        persist_request,
        initial_state
    )


@router.get("/requests/{request_id}")
def get_pto_request(
    request_id: str,
    current_user: dict = Depends(get_current_user),
):

    with get_workflow_graph() as graph:

        snapshot = graph.get_state(
            workflow_config(request_id)
        )

        if not snapshot.values:

            raise HTTPException(
                status_code=404,
                detail="Leave request not found."
            )

        authorize_request_access(
            current_user,
            snapshot.values["employee_id"]
        )

        return snapshot.values


def persist_manager_decision(
    request_id: str,
    decision: PTODecision,
    current_user: dict
):

    with get_workflow_graph() as graph:

        config = workflow_config(request_id)

        snapshot = graph.get_state(config)

        if not snapshot.values:

            raise HTTPException(
                status_code=404,
                detail="Leave request not found."
            )

        authorize_approval(
            current_user,
            snapshot.values["employee_id"]
        )

        if (
            snapshot.values.get("status")
            != "WAITING_FOR_HUMAN"
            or "human_approval" not in snapshot.next
        ):

            raise HTTPException(
                status_code=409,
                detail="Request is not awaiting approval."
            )

        graph.invoke(
            Command(
                resume={
                    "approved": decision.approved,
                    "reviewer_id": current_user["employee_id"],
                    "comments": decision.comments
                }
            ),
            config=config
        )

        return graph.get_state(config).values

def load_pending_request(
    request_id: str,
    current_user: dict
):

    with get_workflow_graph() as graph:

        snapshot = graph.get_state(
            workflow_config(request_id)
        )

        if not snapshot.values:

            raise HTTPException(
                status_code=404,
                detail="Leave request not found."
            )

        state = snapshot.values

        authorize_approval(
            current_user,
            state["employee_id"]
        )

        if (
            state.get("status") != "WAITING_FOR_HUMAN"
            or "human_approval" not in snapshot.next
        ):

            raise HTTPException(
                status_code=409,
                detail="Request is not awaiting approval."
            )

        return state

def persist_manager_decision(
    request_id: str,
    decision: PTODecision,
    current_user: dict
):

    with get_workflow_graph() as graph:

        config = workflow_config(request_id)

        snapshot = graph.get_state(config)

        if not snapshot.values:

            raise HTTPException(
                status_code=404,
                detail="Leave request not found."
            )

        authorize_approval(
            current_user,
            snapshot.values["employee_id"]
        )

        if (
            snapshot.values.get("status")
            != "WAITING_FOR_HUMAN"
            or "human_approval" not in snapshot.next
        ):

            raise HTTPException(
                status_code=409,
                detail="Request is not awaiting approval."
            )

        graph.invoke(
            Command(
                resume={
                    "approved": decision.approved,
                    "reviewer_id": current_user["employee_id"],
                    "comments": decision.comments
                }
            ),
            config=config
        )

        return graph.get_state(config).values


@router.post("/requests/{request_id}/decision")
async def decide_pto_request(
    request_id: str,
    decision: PTODecision,
    current_user: dict = Depends(get_current_user),
):

    require_manager(current_user)

    async with get_request_lock(request_id):

        state = await run_in_threadpool(
            load_pending_request,
            request_id,
            current_user
        )

        if decision.approved:

            today = datetime.now(
                ZoneInfo("Asia/Kolkata")
            ).date()

            await validate_pto_submission(
                employee_id=state["employee_id"],
                requested_days=state["requested_days"],
                start_date=date.fromisoformat(
                    state["start_date"]
                ),
                today=today
            )

        return await run_in_threadpool(
            persist_manager_decision,
            request_id,
            decision,
            current_user
        )