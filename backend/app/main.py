from fastapi.middleware.cors import CORSMiddleware
import logging
from fastapi import HTTPException
from pydantic import BaseModel, Field

from fastapi import HTTPException
from pydantic import BaseModel

from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from app.observability.tracing import setup_tracing
from pydantic import BaseModel
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

from app.tools.integrated_hr_assistant import ask_assistant
from app.tools.integrated_hr_assistant_mcp import ask_assistant_mcp
from prometheus_fastapi_instrumentator import Instrumentator

from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer
from app.observability.json_logging import configure_json_logging

from app.security.user_auth import (
    authenticate_user,
    create_user_token,

    verify_user_token,
)

from opentelemetry.instrumentation.httpx import (
    HTTPXClientInstrumentor,
)

from app.agents.enterprise_hr_agent import (
    ask_enterprise_agent
)

from app.security.dependencies import get_current_user

from app.api.pto_routes import router as pto_router

import time
import uuid
import logging

from fastapi import Request

logger = logging.getLogger("hr_api")



app = FastAPI(title="Enterprise HR AI Assistant")
configure_json_logging()
tracer_provider = setup_tracing("hr-policy-fastapi")
HTTPXClientInstrumentor().instrument()

FastAPIInstrumentor.instrument_app(
    app,
    tracer_provider=tracer_provider
)

Instrumentator(
    should_group_status_codes=True,
    should_ignore_untemplated=True,
    excluded_handlers=["/metrics", "/health"],
).instrument(app).expose(
    app,
    endpoint="/metrics",
    include_in_schema=False,
)


class ChatRequest(BaseModel):
    question: str


class ChatResponse(BaseModel):
    answer: str


@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = str(uuid.uuid4())
    start = time.perf_counter()

    try:
        response = await call_next(request)
    except Exception:
        logger.exception("HTTP request failed")
        raise

    if request.url.path not in {"/metrics", "/health"}:
        logger.info(
            "HTTP request completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": round(
                    (time.perf_counter() - start) * 1000, 2
                ),
            },
        )

    return response

# Add immediately after app = FastAPI(...)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(pto_router)

class LeaveRequest(BaseModel):
    employee_id: str
    requested_days: int = Field(gt=0)


class LeaveDecision(BaseModel):
    thread_id: str
    approved: bool


class MCPChatRequest(BaseModel):
    question: str


class MCPChatResponse(BaseModel):
    answer: str


class LoginRequest(BaseModel):
    employee_id: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    employee_id: str
    role: str

bearer_scheme = HTTPBearer(auto_error=False)


@app.post("/auth/login", response_model=LoginResponse)
def login(request: LoginRequest):
    user = authenticate_user(
        request.employee_id,
        request.password,
    )

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid employee ID or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return LoginResponse(
        access_token=create_user_token(user),
        employee_id=user["employee_id"],
        role=user["role"]
    )

@app.post("/chat/mcp", response_model=MCPChatResponse)
async def chat_with_mcp(
    request: MCPChatRequest,
    current_user: dict = Depends(get_current_user),
):
    try:
        answer = await ask_assistant_mcp(
            request.question,
            authenticated_employee_id=current_user["employee_id"],
        )

        return MCPChatResponse(answer=answer or "")

    except Exception:


        logging.exception("MCP chat request failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to process the MCP chat request.",
        )


@app.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user),):
    answer = ask_assistant(request.question)
    return ChatResponse(answer=answer)

@app.post(
    "/chat/agent",
    response_model=ChatResponse
)
async def chat_with_agent(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user),
):

    try:

        answer = await ask_enterprise_agent(
            question=request.question,
            authenticated_employee_id=(
                current_user["employee_id"]
            )
        )

        return ChatResponse(
            answer=answer or ""
        )

    except Exception:

        import logging

        logging.exception(
            "Enterprise agent request failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process the agent request."
        )


@app.get("/health")
def health():
    return {"status": "UP"}
