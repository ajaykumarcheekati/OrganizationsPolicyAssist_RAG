import logging
from datetime import date

from fastapi import HTTPException

from app.tools.mcp_client import get_mcp_session

from app.agents.enterprise_hr_agent import (
    extract_mcp_result
)

from app.agents.guardrails import (
    EligibilityResult,
    PolicySearchResult,
    validate_eligibility,
    calculate_notice_period,
)


async def invoke_mcp_tool(
    employee_id: str,
    tool_name: str,
    arguments: dict,
) -> str:

    try:

        async with get_mcp_session(employee_id) as session:

            result = await session.call_tool(
                tool_name,
                arguments=arguments
            )

        return extract_mcp_result(result)

    except Exception as exc:

        logging.exception(
            "MCP tool invocation failed: %s",
            tool_name
        )

        raise HTTPException(
            status_code=503,
            detail="Unable to communicate with HR services."
        ) from exc


async def validate_pto_submission(
    employee_id: str,
    requested_days: int,
    start_date: date,
    today: date,
):

    if start_date < today:

        raise HTTPException(
            status_code=422,
            detail="Start date cannot be in the past."
        )

    # Step 1: Retrieve eligibility information.

    output = await invoke_mcp_tool(
        employee_id=employee_id,
        tool_name="check_employee_leave_eligibility",
        arguments={
            "employee_id": employee_id,
            "requested_days": requested_days
        }
    )

    # Step 2: Validate outside the MCP context.

    try:

        eligibility = EligibilityResult.model_validate_json(
            output
        )

        validation = validate_eligibility(
            result=eligibility,
            authenticated_employee_id=employee_id,
            requested_days=requested_days
        )

    except (ValueError, TypeError) as exc:

        raise HTTPException(
            status_code=502,
            detail="Invalid eligibility response."
        ) from exc

    if validation.status == "VALIDATION_FAILED":

        raise HTTPException(
            status_code=502,
            detail="Eligibility verification failed."
        )

    if validation.status == "INSUFFICIENT_BALANCE":

        raise HTTPException(
            status_code=409,
            detail="Insufficient PTO balance."
        )

    if not eligibility.eligible:

        raise HTTPException(
            status_code=409,
            detail="Additional HR verification required."
        )

    # Step 3: Retrieve policy evidence.

    policy_output = await invoke_mcp_tool(
        employee_id=employee_id,
        tool_name="search_hr_policy",
        arguments={
            "question": (
                f"Annual leave planning and scheduling "
                f"requirements for {requested_days} days "
                f"of PTO, notice periods and approvals."
            )
        }
    )

    try:

        policy = PolicySearchResult.model_validate_json(
            policy_output
        )

    except (ValueError, TypeError) as exc:

        raise HTTPException(
            status_code=502,
            detail="Invalid policy response."
        ) from exc

    valid_evidence = [
        item.model_dump()
        for item in policy.result
        if item.text.strip() and item.pages
    ]

    if not valid_evidence:

        raise HTTPException(
            status_code=503,
            detail="Policy evidence unavailable."
        )

    # Step 4: Deterministic notice calculation.

    notice = calculate_notice_period(
        requested_days=requested_days,
        start_date=start_date.isoformat(),
        today=today
    )

    return {
        "available_days": eligibility.available_days,
        "remaining_days_if_approved": (
            eligibility.remaining_days_if_approved
        ),
        "notice_assessment": notice,
        "policy_evidence": valid_evidence,
        "validation_status": "NEEDS_REVIEW"
    }