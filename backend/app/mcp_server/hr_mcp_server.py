
import uvicorn

from mcp.server.fastmcp import FastMCP
from app.retrieval.retrieve_policy import retrieve
from app.tools.leave_eligibility import check_leave_eligibility
from app.observability.tracing import setup_tracing
setup_tracing("hr-policy-mcp-server")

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
from starlette.middleware.authentication import AuthenticationMiddleware

from app.security.identity import verify_identity_token

import jwt

from starlette.requests import Request
from starlette.responses import JSONResponse

from mcp.server.fastmcp import Context
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from app.security.identity import verify_identity_token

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


def authorize_employee_access(
    authenticated_employee_id: str,
    requested_employee_id: str
) -> bool:
    return authenticated_employee_id == requested_employee_id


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
