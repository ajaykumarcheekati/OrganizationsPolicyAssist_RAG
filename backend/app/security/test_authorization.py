from fastapi import HTTPException

from app.security.authorization import (
    authorize_request_access,
    authorize_approval,
)


E101 = {
    "employee_id": "E101",
    "role": "employee"
}

E102 = {
    "employee_id": "E102",
    "role": "employee"
}

M001 = {
    "employee_id": "M001",
    "role": "manager"
}

M002 = {
    "employee_id": "M002",
    "role": "manager"
}


def test_case(
    name,
    function,
    user,
    employee_id,
    expected
):

    try:

        function(user, employee_id)
        actual = 200

    except HTTPException as exc:

        actual = exc.status_code

    assert actual == expected, (
        f"{name}: Expected {expected}, got {actual}"
    )

    print(f"[PASS] {name}: {actual}")


if __name__ == "__main__":

    test_case(
        "Employee reads own request",
        authorize_request_access,
        E101, "E101", 200
    )

    test_case(
        "Employee reads another employee request",
        authorize_request_access,
        E101, "E102", 403
    )

    test_case(
        "Assigned manager reads request",
        authorize_request_access,
        M001, "E101", 200
    )

    test_case(
        "Unassigned manager reads request",
        authorize_request_access,
        M002, "E101", 403
    )

    test_case(
        "Employee attempts self approval",
        authorize_approval,
        E101, "E101", 403
    )

    test_case(
        "Assigned manager approves",
        authorize_approval,
        M001, "E101", 200
    )

    test_case(
        "Unassigned manager attempts approval",
        authorize_approval,
        M002, "E101", 403
    )

    test_case(
        "Unknown employee",
        authorize_approval,
        M001, "E999", 403
    )

    print("\nAll authorization tests passed.")