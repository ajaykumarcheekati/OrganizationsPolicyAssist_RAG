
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


tracer = trace.get_tracer("hr-policy-mcp-server")

mcp = FastMCP(
    "HR Policy Assistant",
    host="127.0.0.1",
    port=8001
)



def authorize_employee_access(
    authenticated_employee_id: str,
    requested_employee_id: str
) -> bool:
    return authenticated_employee_id == requested_employee_id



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
        authenticated_employee_id = "E101"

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


if __name__ == "__main__":
    # FastMCP exposes a Streamable HTTP ASGI application.
    app = mcp.streamable_http_app()

    # Extract incoming trace context and create HTTP spans.
    instrumented_app = OpenTelemetryMiddleware(app)

    # Run the instrumented application on the existing port.
    uvicorn.run(
        instrumented_app,
        host="127.0.0.1",
        port=8001
    )
