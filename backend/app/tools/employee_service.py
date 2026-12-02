
EMPLOYEES = {
    "E101": {
        "name": "Rahul",
        "pto_balance": 7,
        "employment_status": "ACTIVE"
    },
    "E102": {
        "name": "Priya",
        "pto_balance": 2,
        "employment_status": "ACTIVE"
    }
}


def get_employee_leave_balance(employee_id: str):
    employee = EMPLOYEES.get(employee_id)

    if employee is None:
        return {
            "error": "Employee not found"
        }

    return {
        "employee_id": employee_id,
        **employee
    }


    