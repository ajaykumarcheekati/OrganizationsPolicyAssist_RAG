from datetime import date
from typing import Any
from .leave_repo import (
    get_leave_balance,
    get_leave_requests,
    apply_leave as repo_apply_leave,
    approve_leave_request as repo_approve_leave_request,
    reject_leave_request as repo_reject_leave_request,
    cancel_leave_request as repo_cancel_leave_request,
)
import uvicorn

from mcp.server.fastmcp import FastMCP
from app.retrieval.retrieve_policy import retrieve
from app.tools.leave_eligibility import check_leave_eligibility
from app.observability.tracing import setup_tracing

from opentelemetry import trace
from opentelemetry.instrumentation.asgi import (
    OpenTelemetryMiddleware,
)

from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token
from app.security.mcp_token_verifier import HRTokenVerifier

import jwt
from starlette.authentication import (
    AuthCredentials,
    AuthenticationBackend,
    AuthenticationError,
    SimpleUser,
)


from starlette.requests import Request
from starlette.responses import JSONResponse

from mcp.server.transport_security import TransportSecuritySettings
from app.security.identity import verify_identity_token
from .db import get_connection

setup_tracing("hr-policy-mcp-server")
tracer = trace.get_tracer("hr-policy-mcp-server")

mcp = FastMCP(
    "HR Policy Assistant",
    host="127.0.0.1",
    port=8001,
    token_verifier=HRTokenVerifier(),
    auth=AuthSettings(
        issuer_url="http://127.0.0.1:8000",
        resource_server_url="http://127.0.0.1:8001",
        required_scopes=["hr:leave:read"],
    ),
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "mcp:8001",
            "localhost:8001",
            "127.0.0.1:8001",
        ],
    ),
)


class MCPAuthenticationBackend(AuthenticationBackend):
    async def authenticate(self, conn):
        authorization = conn.headers.get("authorization", "")

        if not authorization.startswith("Bearer "):
            raise AuthenticationError("Missing Bearer token")

        token = authorization.removeprefix("Bearer ").strip()

        try:
            employee_id = verify_identity_token(token)
        except jwt.InvalidTokenError:
            raise AuthenticationError("Invalid or expired token")

        return (
            AuthCredentials(["authenticated"]),
            SimpleUser(employee_id),
        )


class JWTAuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope)

        if request.url.path != "/mcp":
            await self.app(scope, receive, send)
            return

        authorization = request.headers.get("authorization", "")

        if not authorization.startswith("Bearer "):
            response = JSONResponse(
                {"error": "Missing Bearer token"},
                status_code=401,
            )
            await response(scope, receive, send)
            return

        token = authorization.removeprefix("Bearer ").strip()

        try:
            employee_id = verify_identity_token(token)
        except jwt.InvalidTokenError:
            response = JSONResponse(
                {"error": "Invalid or expired token"},
                status_code=401,
            )
            await response(scope, receive, send)
            return

        # Make verified identity available in ASGI scope.
        scope["authenticated_employee_id"] = employee_id

        await self.app(scope, receive, send)


def authorize_employee_access(
    authenticated_employee_id: str,
    requested_employee_id: str
) -> bool:
    return authenticated_employee_id == requested_employee_id

def _get_authenticated_employee() -> tuple[str, str]:
    access_token = get_access_token()
    if access_token is None or not access_token.subject:
        raise PermissionError("Authentication required.")

    employee_id = access_token.subject

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT role FROM employees WHERE employee_id = %s",
                (employee_id,),
            )
            row = cur.fetchone()

    if not row:
        raise PermissionError(f"Employee '{employee_id}' not found in HR database.")

    return employee_id, row["role"].upper()

@mcp.tool()
def get_pending_approvals() -> dict[str, Any]:
    """Fetch PENDING leave requests for the authenticated manager's direct reports.
    Restricted to callers with MANAGER or HR role.
    """
    with tracer.start_as_current_span("mcp.get_pending_approvals") as span:
        span.set_attribute("mcp.tool_name", "get_pending_approvals")
        try:
            manager_id, role = _get_authenticated_employee()
        except PermissionError as exc:
            span.set_attribute("security.access_denied", True)
            return {"ok": False, "error": "ACCESS_DENIED", "message": str(exc)}

        if role not in ("MANAGER", "HR"):
            span.set_attribute("security.access_denied", True)
            return {
                "ok": False,
                "error": "ACCESS_DENIED",
                "message": "Forbidden: only MANAGER or HR roles can view pending approvals.",
            }

        query = """
            SELECT
                lr.request_id,
                lr.employee_id,
                e.full_name AS employee_name,
                lr.leave_type,
                lr.start_date,
                lr.end_date,
                lr.days_requested,
                lr.reason,
                lr.status
            FROM leave_requests lr
            JOIN employees e ON e.employee_id = lr.employee_id
            WHERE UPPER(lr.status) = 'PENDING'
              AND (%s = 'HR' OR e.manager_id = %s)
            ORDER BY lr.start_date ASC
        """

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (role, manager_id))
                rows = cur.fetchall()

        return {
            "ok": True,
            "manager_id": manager_id,
            "requests": [
                {
                    "request_id": r["request_id"],
                    "employee_id": r["employee_id"],
                    "employee_name": r["employee_name"],
                    "leave_type": r["leave_type"],
                    "start_date": r["start_date"].isoformat(),
                    "end_date": r["end_date"].isoformat(),
                    "days_requested": float(r["days_requested"]),
                    "reason": r["reason"],
                    "status": r["status"],
                }
                for r in rows
            ],
        }
    
@mcp.tool()
def search_hr_policy(question: str) -> list[dict]:
    """Search company HR policies for rules, notice periods,
    eligibility requirements, and approval conditions.
    """
    with tracer.start_as_current_span(
        "mcp.search_hr_policy"
    ) as span:

        span.set_attribute("mcp.tool_name", "search_hr_policy")

        if not question.strip():
            return [{"error": "Question cannot be empty."}]

        results = retrieve(question, top_k=3)

        return [
            {
                "section": r["section"],
                "pages": r["pages"],
                "text": r["text"]
            }
            for r in results
        ]


@mcp.tool()
def reject_leave_request(
    request_id: int,
    note: str = "",
) -> dict[str, Any]:
    """Reject a PENDING leave request for a direct report.
    Restricted to callers with MANAGER or HR role.
    """
    manager_id, role = _get_authenticated_employee()
    if role not in ("MANAGER", "HR"):
        return {
            "ok": False,
            "error": "Forbidden: only MANAGER or HR roles can reject leave requests.",
        }

    return repo_reject_leave_request(
        manager_id=manager_id,
        request_id=request_id,
        note=note,
    )

@mcp.tool()
def cancel_leave_request(request_id: int, reason: str | None = None) -> dict:
    """Cancel the signed-in employee's own pending or future approved leave request."""
    employee_id, _ = _get_authenticated_employee()  # from JWT context

    return repo_cancel_leave_request(
            employee_id=employee_id,
            request_id=request_id,
            note=reason,
        )
    
@mcp.tool()
def check_employee_leave_eligibility(
    employee_id: str,
    requested_days: int
) -> dict:
    """Check an employee's PTO balance and employment status.
    This does not approve or deduct leave.
    """
    with tracer.start_as_current_span(
        "mcp.check_employee_leave_eligibility"
    ) as span:

        # DEVELOPMENT ONLY:
        # Simulated authenticated employee identity.
        # Never derive this value from the LLM arguments.
        access_token = get_access_token()

        if access_token is None or not access_token.subject:
            span.set_attribute("security.access_denied", True)

            return {
                "error": "ACCESS_DENIED",
                "message": "Authentication required."
            }

        authenticated_employee_id = access_token.subject


        if not authorize_employee_access(
            authenticated_employee_id,
            employee_id
        ):
            span.set_attribute("security.access_denied", True)

            return {
                "error": "ACCESS_DENIED",
                "message": "You are not authorized to access this employee's leave information."
            }

        return check_leave_eligibility(
            employee_id,
            requested_days
        )


@mcp.tool()
def get_my_leave_balance(year: int = 2026) -> dict[str, Any]:
    """Fetch the authenticated employee's own leave balances for the given year."""
    employee_id, _ = _get_authenticated_employee()
    balances = get_leave_balance(employee_id=employee_id, year=year)
    return {
        "employee_id": employee_id,
        "year": year,
        "balances": [
            {
                "leave_type": row["leave_type"],
                "total_days": float(row["total_days"]),
                "used_days": float(row["used_days"]),
                "remaining_days": float(row["remaining_days"]),
            }
            for row in balances
        ],
    }


@mcp.tool()
def apply_leave(
    leave_type: str,
    start_date: str,
    end_date: str,
    days_requested: float,
    reason: str = "",
) -> dict[str, Any]:
    """
    Submit a new PENDING leave request for the authenticated employee.
    Dates must be in YYYY-MM-DD format.
    """
    employee_id, _ = _get_authenticated_employee()
    result = repo_apply_leave(
        employee_id=employee_id,
        leave_type=leave_type.upper(),
        start_date=date.fromisoformat(start_date),
        end_date=date.fromisoformat(end_date),
        days_requested=days_requested,
        reason=reason,
    )
    if not result["ok"]:
        return result

    req = result["request"]
    return {
        "ok": True,
        "request": {
            "request_id": req["request_id"],
            "employee_id": req["employee_id"],
            "leave_type": req["leave_type"],
            "start_date": req["start_date"].isoformat(),
            "end_date": req["end_date"].isoformat(),
            "days_requested": float(req["days_requested"]),
            "status": req["status"],
        },
    }

@mcp.tool()
def get_my_leave_requests(status: str = "") -> dict[str, Any]:
    """Fetch the authenticated employee's own leave requests.
    Optional status filter: PENDING, APPROVED, REJECTED, or CANCELLED.
    """
    with tracer.start_as_current_span("mcp.get_my_leave_requests") as span:
        span.set_attribute("mcp.tool_name", "get_my_leave_requests")
        try:
            employee_id, _ = _get_authenticated_employee()
        except PermissionError as exc:
            span.set_attribute("security.access_denied", True)
            return {"ok": False, "error": "ACCESS_DENIED", "message": str(exc)}

        rows = get_leave_requests(
            employee_id=employee_id,
            status=status.strip().upper() or None,
        )
        return {
            "ok": True,
            "employee_id": employee_id,
            "requests": [
                {
                    "request_id": r["request_id"],
                    "leave_type": r["leave_type"],
                    "start_date": r["start_date"].isoformat(),
                    "end_date": r["end_date"].isoformat(),
                    "days_requested": float(r["days_requested"]),
                    "reason": r["reason"],
                    "status": r["status"],
                    "approver_id": r["approver_id"],
                    "decision_note": r["decision_note"],
                }
                for r in rows
            ],
        }
    
@mcp.tool()
def approve_leave_request(
    request_id: int,
    note: str = "",
) -> dict[str, Any]:
    """
    Approve a PENDING leave request for a direct report and atomically deduct balance.
    Restricted to callers with MANAGER or HR role.
    """
    manager_id, role = _get_authenticated_employee()
    if role not in ("MANAGER", "HR"):
        return {
            "ok": False,
            "error": "Forbidden: only MANAGER or HR roles can approve leave requests.",
        }

    result = repo_approve_leave_request(
        manager_id=manager_id,
        request_id=request_id,
        note=note,
    )
    if result.get("ok") and "remaining_days" in result:
        result["remaining_days"] = float(result["remaining_days"])
    return result

if __name__ == "__main__":
    # FastMCP exposes a Streamable HTTP ASGI application.
    app = mcp.streamable_http_app()

    # Extract incoming trace context and create HTTP spans.
    instrumented_app = OpenTelemetryMiddleware(app)

    # Run the instrumented application on the existing port.
    uvicorn.run(
        instrumented_app,
        host="0.0.0.0",
        port=8001
    )
