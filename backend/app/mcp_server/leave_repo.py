from datetime import date
from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal
from typing import Any
from .db import get_connection


def get_leave_balance(employee_id: str, year: int = 2026) -> list[dict]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT leave_type, year, total_days, used_days, remaining_days
                FROM leave_balances
                WHERE employee_id = %s AND year = %s
                ORDER BY leave_type
                """,
                (employee_id, year),
            )
            return cur.fetchall()


def apply_leave(
    employee_id: str,
    leave_type: str,
    start_date: date,
    end_date: date,
    days_requested: float,
    reason: str = "",
) -> dict:
    year = start_date.year
    with get_connection() as conn:
        with conn.cursor() as cur:
            # 1. Check available balance first
            cur.execute(
                """
                SELECT remaining_days
                FROM leave_balances
                WHERE employee_id = %s AND leave_type = %s AND year = %s
                """,
                (employee_id, leave_type, year),
            )
            bal = cur.fetchone()
            if not bal:
                return {"ok": False, "error": f"No {leave_type} balance record for {year}."}
            if bal["remaining_days"] < Decimal(str(days_requested)):
                return {
                    "ok": False,
                    "error": f"Insufficient {leave_type} balance. Available: {bal['remaining_days']} days.",
                }

            # 2. Insert pending request
            cur.execute(
                """
                INSERT INTO leave_requests
                    (employee_id, leave_type, start_date, end_date, days_requested, reason, status)
                VALUES (%s, %s, %s, %s, %s, %s, 'PENDING')
                RETURNING request_id, employee_id, leave_type, start_date, end_date, days_requested, status
                """,
                (employee_id, leave_type, start_date, end_date, days_requested, reason),
            )
            row = cur.fetchone()
            return {"ok": True, "request": row}


def approve_leave_request(manager_id: str, request_id: int, note: str = "") -> dict:
    # Single transaction: either both UPDATEs succeed or psycopg rolls back automatically
    with get_connection() as conn:
        with conn.cursor() as cur:
            # 1. Verify request is PENDING and belongs to a direct report of manager_id
            cur.execute(
                """
                UPDATE leave_requests lr
                SET status        = 'APPROVED',
                    approver_id   = %s,
                    decision_note = %s,
                    updated_at    = NOW()
                FROM employees e
                WHERE lr.request_id  = %s
                  AND lr.employee_id = e.employee_id
                  AND e.manager_id   = %s
                  AND lr.status      = 'PENDING'
                RETURNING lr.request_id,
                          lr.employee_id,
                          lr.leave_type,
                          lr.days_requested,
                          EXTRACT(YEAR FROM lr.start_date)::INT AS leave_year
                """,
                (manager_id, note, request_id, manager_id),
            )
            req = cur.fetchone()
            if not req:
                return {
                    "ok": False,
                    "error": "Request not found, already processed, or you are not the employee's manager.",
                }

            # 2. Deduct balance atomically
            cur.execute(
                """
                UPDATE leave_balances
                SET used_days = used_days + %s
                WHERE employee_id = %s
                  AND leave_type  = %s
                  AND year        = %s
                  AND (total_days - used_days) >= %s
                RETURNING remaining_days
                """,
                (
                    req["days_requested"],
                    req["employee_id"],
                    req["leave_type"],
                    req["leave_year"],
                    req["days_requested"],
                ),
            )
            updated_bal = cur.fetchone()
            if not updated_bal:
                # Raise to trigger automatic rollback of the status UPDATE above
                raise ValueError(
                    f"Insufficient balance for {req['employee_id']} ({req['leave_type']})."
                )

            return {
                "ok": True,
                "request_id": req["request_id"],
                "employee_id": req["employee_id"],
                "status": "APPROVED",
                "remaining_days": updated_bal["remaining_days"],
            }

def get_leave_requests(employee_id: str, status: str | None = None) -> list[dict]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            if status:
                cur.execute(
                    """
                    SELECT request_id, leave_type, start_date, end_date,
                           days_requested, reason, status, approver_id,
                           decision_note, created_at
                    FROM leave_requests
                    WHERE employee_id = %s AND status = %s
                    ORDER BY created_at DESC
                    """,
                    (employee_id, status.upper()),
                )
            else:
                cur.execute(
                    """
                    SELECT request_id, leave_type, start_date, end_date,
                           days_requested, reason, status, approver_id,
                           decision_note, created_at
                    FROM leave_requests
                    WHERE employee_id = %s
                    ORDER BY created_at DESC
                    """,
                    (employee_id,),
                )
            return cur.fetchall()

def reject_leave_request(
    manager_id: str,
    request_id: int,
    note: str = "",
) -> dict[str, Any]:
    """Reject a PENDING leave request for a direct report (no balance deduction)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT lr.request_id, lr.employee_id, lr.status, e.manager_id
                FROM leave_requests lr
                JOIN employees e ON e.employee_id = lr.employee_id
                WHERE lr.request_id = %s
                FOR UPDATE
                """,
                (request_id,),
            )
            row = cur.fetchone()
            if not row:
                return {"ok": False, "error": f"Leave request {request_id} not found."}
            if row["status"].upper() != "PENDING":
                return {"ok": False, "error": f"Request {request_id} is already {row['status']}."}
            if row["manager_id"] != manager_id:
                return {"ok": False, "error": "You are not authorized to reject this request."}

            cur.execute(
                """
                UPDATE leave_requests
                SET status = 'REJECTED',
                    approver_id = %s,
                    decision_note = %s
                WHERE request_id = %s
                RETURNING request_id, employee_id, leave_type, start_date, end_date, status
                """,
                (manager_id, note, request_id),
            )
            updated = cur.fetchone()
        conn.commit()

    return {
        "ok": True,
        "request": {
            "request_id": updated["request_id"],
            "employee_id": updated["employee_id"],
            "leave_type": updated["leave_type"],
            "start_date": updated["start_date"].isoformat(),
            "end_date": updated["end_date"].isoformat(),
            "status": updated["status"],
        },
    }



def cancel_leave_request(
    employee_id: str,
    request_id: int,
    note: str = "",
) -> dict[str, Any]:
    """Cancel the employee's own PENDING or future APPROVED leave request (refunds balance if APPROVED)."""
    today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date()

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT request_id, employee_id, leave_type, start_date, end_date, days_requested, status
                FROM leave_requests
                WHERE request_id = %s
                FOR UPDATE
                """,
                (request_id,),
            )
            row = cur.fetchone()
            if not row:
                return {"ok": False, "error": f"Leave request {request_id} not found."}

            #print both input and row emp id for debugging
            print("[input employee_id]", employee_id)
            print("table employee_id", row["employee_id"] )
            if row["employee_id"] != employee_id:
                return {"ok": False, "error": "You are not authorized to cancel this request."}

            previous_status = row["status"].upper()
            if previous_status in ("REJECTED", "CANCELLED"):
                return {"ok": False, "error": f"Request {request_id} is already {row['status']}."}
            if row["start_date"] <= today_ist:
                return {"ok": False, "error": "Cannot cancel a leave request that has already started or passed."}

            cur.execute(
                """
                UPDATE leave_requests
                SET status = 'CANCELLED',
                    decision_note = %s
                WHERE request_id = %s
                RETURNING request_id, employee_id, leave_type, start_date, end_date, status
                """,
                (note, request_id),
            )
            updated = cur.fetchone()

            refunded_days = 0
            if previous_status == "APPROVED":
                cur.execute(
                    """
                    UPDATE leave_balances
                    SET used_days = GREATEST(used_days - %s, 0)
                    WHERE employee_id = %s AND leave_type = %s AND year = %s
                    """,
                    (row["days_requested"], employee_id, row["leave_type"], row["start_date"].year),
                )
                refunded_days = row["days_requested"]

        conn.commit()

    return {
        "ok": True,
        "previous_status": previous_status,
        "refunded_days": refunded_days,
        "request": {
            "request_id": updated["request_id"],
            "employee_id": updated["employee_id"],
            "leave_type": updated["leave_type"],
            "start_date": updated["start_date"].isoformat(),
            "end_date": updated["end_date"].isoformat(),
            "status": updated["status"],
        },
    }