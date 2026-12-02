
from app.tools.employee_service import get_employee_leave_balance


def check_leave_eligibility(
    employee_id: str,
    requested_days: int
):
    if requested_days <= 0:
        return {
            "eligible": False,
            "reason": "Requested days must be positive."
        }

    employee = get_employee_leave_balance(employee_id)

    if "error" in employee:
        return {
            "eligible": False,
            "reason": employee["error"]
        }

    if employee["employment_status"] != "ACTIVE":
        return {
            "eligible": False,
            "reason": "Employee is not active."
        }

    available = employee["pto_balance"]
    sufficient_balance = available >= requested_days

    return {
        "employee_id": employee_id,
        "requested_days": requested_days,
        "available_days": available,
        "remaining_days_if_approved": (
            available - requested_days
            if sufficient_balance else None
        ),
        "sufficient_balance": sufficient_balance,
        "eligible": sufficient_balance,
        "reason": (
            "Sufficient PTO balance; other policy "
            "conditions and manager approval still apply."
            if sufficient_balance
            else "Insufficient PTO balance."
        ),
        "approval_status": "NOT_REQUESTED"
    }


if __name__ == "__main__":
    for employee_id, days in [
        ("E101", 5),
        ("E102", 5),
        ("E999", 5)
    ]:
        print(
            employee_id,
            check_leave_eligibility(employee_id, days)
        )
