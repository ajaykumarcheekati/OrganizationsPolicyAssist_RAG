from fastapi import HTTPException

from app.security.user_auth import USERS


def require_employee(current_user: dict):

    if current_user.get("role") != "employee":

        raise HTTPException(
            status_code=403,
            detail="Employee role required."
        )


def require_manager(current_user: dict):

    if current_user.get("role") != "manager":

        raise HTTPException(
            status_code=403,
            detail="Manager role required."
        )


def is_assigned_manager(
    manager_id: str,
    employee_id: str
) -> bool:

    manager = USERS.get(manager_id)
    employee = USERS.get(employee_id)

    if not manager or not employee:
        return False

    return (
        manager.get("role") == "manager"
        and employee.get("role") == "employee"
        and employee.get("manager_id") == manager_id
    )


def authorize_request_access(
    current_user: dict,
    employee_id: str
):

    user_id = current_user["employee_id"]

    if (
        current_user.get("role") == "employee"
        and user_id == employee_id
    ):
        return

    if is_assigned_manager(user_id, employee_id):
        return

    raise HTTPException(
        status_code=403,
        detail="Access to this leave request denied."
    )


def authorize_approval(
    current_user: dict,
    employee_id: str
):

    require_manager(current_user)

    if not is_assigned_manager(
        current_user["employee_id"],
        employee_id
    ):

        raise HTTPException(
            status_code=403,
            detail="Not the assigned manager."
        )