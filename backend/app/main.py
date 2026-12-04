
from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from app.observability.tracing import setup_tracing
from pydantic import BaseModel
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

from app.tools.integrated_hr_assistant import ask_assistant
from app.tools.integrated_hr_assistant_mcp import ask_assistant_mcp

app = FastAPI(title="Enterprise HR AI Assistant")
tracer_provider = setup_tracing("hr-policy-fastapi")
HTTPXClientInstrumentor().instrument()

FastAPIInstrumentor.instrument_app(
    app,
    tracer_provider=tracer_provider
)

from opentelemetry.instrumentation.httpx import (
    HTTPXClientInstrumentor,
)

HTTPXClientInstrumentor().instrument()

class ChatRequest(BaseModel):
    question: str


class ChatResponse(BaseModel):
    answer: str

from fastapi.middleware.cors import CORSMiddleware

# Add immediately after app = FastAPI(...)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    answer = ask_assistant(request.question)
    return ChatResponse(answer=answer)


@app.get("/health")
def health():
    return {"status": "UP"}



from uuid import uuid4
from fastapi import HTTPException
from pydantic import BaseModel, Field
from langgraph.types import Command

from app.workflows.leave_approval_workflow import graph


class LeaveRequest(BaseModel):
    employee_id: str
    requested_days: int = Field(gt=0)


class LeaveDecision(BaseModel):
    thread_id: str
    approved: bool


@app.post("/leave/request")
def create_leave_request(request: LeaveRequest):
    thread_id = str(uuid4())

    config = {
        "configurable": {"thread_id": thread_id}
    }

    result = graph.invoke(
        {
            "employee_id": request.employee_id,
            "requested_days": request.requested_days
        },
        config=config
    )

    interrupts = result.get("__interrupt__", [])

    if interrupts:
        return {
            "thread_id": thread_id,
            "status": "WAITING_FOR_HUMAN",
            "approval_request": interrupts[0].value
        }

    return {
        "thread_id": thread_id,
        "status": result["status"],
        "message": result["message"]
    }


@app.post("/leave/decision")
def decide_leave_request(decision: LeaveDecision):
    config = {
        "configurable": {
            "thread_id": decision.thread_id
        }
    }

    snapshot = graph.get_state(config)

    if not snapshot.values:
        raise HTTPException(
            status_code=404,
            detail="Leave workflow not found"
        )

    if not snapshot.interrupts:
        raise HTTPException(
            status_code=409,
            detail="Workflow is not awaiting approval"
        )

    result = graph.invoke(
        Command(resume={"approved": decision.approved}),
        config=config
    )

    return {
        "thread_id": decision.thread_id,
        "status": result["status"],
        "message": result["message"]
    }



from fastapi import HTTPException
from pydantic import BaseModel


class MCPChatRequest(BaseModel):
    question: str


class MCPChatResponse(BaseModel):
    answer: str


@app.post("/chat/mcp", response_model=MCPChatResponse)
async def chat_with_mcp(request: MCPChatRequest):
    try:
        # DEVELOPMENT ONLY:
        # Simulates an authenticated E101 session.
        authenticated_employee_id = "E101"

        answer = await ask_assistant_mcp(
            request.question,
            authenticated_employee_id=authenticated_employee_id,
        )

        return MCPChatResponse(answer=answer or "")

    except Exception:
        import logging
        logging.exception("MCP chat request failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to process the MCP chat request."
        )