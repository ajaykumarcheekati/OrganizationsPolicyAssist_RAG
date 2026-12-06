import os

from pathlib import Path
from contextlib import contextmanager

from langgraph.checkpoint.sqlite import SqliteSaver

from app.workflows.pto_approval_workflow import (
    create_graph
)


DEFAULT_DB_PATH = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "checkpoints"
    / "pto_workflows.db"
)


def list_workflow_requests():
    db_path = Path(
        os.getenv(
            "CHECKPOINT_DB_PATH",
            str(DEFAULT_DB_PATH)
        )
    )

    db_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    requests = []
    seen_threads = set()

    with SqliteSaver.from_conn_string(
        str(db_path)
    ) as checkpointer:

        for checkpoint in checkpointer.list(None):

            thread_id = checkpoint.config[
                "configurable"
            ]["thread_id"]

            if thread_id in seen_threads:
                continue

            seen_threads.add(thread_id)

            values = checkpoint.checkpoint.get(
                "channel_values", {}
            )

            required_fields = {
                "request_id",
                "employee_id",
                "requested_days",
                "start_date",
                "status",
                "validation_summary"
            }

            if not required_fields.issubset(values):
                continue

            if values["request_id"] != thread_id:
                continue

            requests.append({
                "request_id": values["request_id"],
                "employee_id": values["employee_id"],
                "requested_days": values["requested_days"],
                "start_date": values["start_date"],
                "status": values["status"],
                "reviewer_id": values.get("reviewer_id"),
                "decision_comments": values.get(
                    "decision_comments"
                ),
                "validation_summary": values[
                    "validation_summary"
                ]
            })

    return requests

@contextmanager
def get_workflow_graph():

    db_path = Path(
        os.getenv(
            "CHECKPOINT_DB_PATH",
            str(DEFAULT_DB_PATH)
        )
    )

    db_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with SqliteSaver.from_conn_string(
        str(db_path)
    ) as checkpointer:

        yield create_graph(checkpointer)