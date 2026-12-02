
from mcp.server.fastmcp import FastMCP
import sys
from pathlib import Path
from app.retrieval.retrieve_policy import retrieve
from app.tools.leave_eligibility import check_leave_eligibility


# Create MCP server
mcp = FastMCP("HR Policy Assistant")


@mcp.tool()
def search_hr_policy(question: str) -> list[dict]:
    """Search company HR policies for rules, notice periods,
    eligibility requirements, and approval conditions.
    """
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
    return check_leave_eligibility(
        employee_id,
        requested_days
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
