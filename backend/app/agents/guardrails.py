from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

from datetime import date, datetime, timedelta



class EligibilityResult(BaseModel):

    model_config = ConfigDict(strict=True)

    employee_id: str

    requested_days: int = Field(gt=0)

    available_days: int = Field(ge=0)

    remaining_days_if_approved: int | None

    sufficient_balance: bool

    eligible: bool

    reason: str

    approval_status: str


class PolicyEvidence(BaseModel):

    section: str

    pages: list[int]

    text: str


class PolicySearchResult(BaseModel):

    result: list[PolicyEvidence]


class ValidationResult(BaseModel):

    status: Literal[
        "CHECKS_PASSED",
        "INSUFFICIENT_BALANCE",
        "NEEDS_REVIEW",
        "VALIDATION_FAILED"
    ]

    reason: str

    policy_check_required: bool = False



def calculate_notice_period(
    requested_days: int,
    start_date: str,
    today: date
) -> dict:

    if requested_days <= 0:
        raise ValueError("Invalid leave duration")

    proposed_date = date.fromisoformat(start_date)

    if proposed_date < today:
        raise ValueError("Start date is in the past")

    # Based on the current PTO policy, section 3.4.
    required_notice_days = (
        28 if requested_days >= 5 else 14
    )

    actual_notice_days = (
        proposed_date - today
    ).days

    recommended_submission_date = (
        proposed_date
        - timedelta(days=required_notice_days)
    )

    return {
        "required_notice_days": required_notice_days,
        "actual_notice_days": actual_notice_days,
        "recommended_submission_date": (
            recommended_submission_date.isoformat()
        ),
        "recommended_notice_met": (
            actual_notice_days >= required_notice_days
        ),
        "notice_shortfall_days": max(
            0,
            required_notice_days - actual_notice_days
        )
    }

def validate_eligibility(
    result: EligibilityResult,
    authenticated_employee_id: str,
    requested_days: int
) -> ValidationResult:

    if result.employee_id != authenticated_employee_id:
        return ValidationResult(
            status="VALIDATION_FAILED",
            reason="Employee identity mismatch."
        )

    if result.requested_days != requested_days:
        return ValidationResult(
            status="VALIDATION_FAILED",
            reason="Requested days mismatch."
        )

    sufficient = result.available_days >= requested_days

    if result.sufficient_balance != sufficient:
        return ValidationResult(
            status="VALIDATION_FAILED",
            reason="Inconsistent balance calculation."
        )

    if not sufficient:

        if (
            result.remaining_days_if_approved is not None
            or result.eligible
        ):
            return ValidationResult(
                status="VALIDATION_FAILED",
                reason="Inconsistent eligibility response."
            )

        return ValidationResult(
            status="INSUFFICIENT_BALANCE",
            reason="Insufficient current PTO balance."
        )

    # Calculate expected remaining balance
    expected_remaining = (
        result.available_days - requested_days
    )

    if result.remaining_days_if_approved != expected_remaining:
        return ValidationResult(
            status="VALIDATION_FAILED",
            reason="Inconsistent remaining balance."
        )

    if not result.eligible:
        return ValidationResult(
            status="NEEDS_REVIEW",
            reason=result.reason
        )

    return ValidationResult(
        status="NEEDS_REVIEW",
        reason="Balance verified. Policy validation pending.",
        policy_check_required=True
    )

