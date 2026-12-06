import uuid

from langgraph.types import Command

from app.workflows.checkpoint_store import (
    get_workflow_graph
)


def submit_request():

    request_id = str(uuid.uuid4())

    config = {
        "configurable": {
            "thread_id": request_id
        }
    }

    initial_state = {
        "request_id": request_id,
        "employee_id": "E101",
        "requested_days": 5,
        "start_date": "2027-01-10",
        "status": "DRAFT",
        "reviewer_id": None,
        "decision_comments": None
    }

    with get_workflow_graph() as graph:

        result = graph.invoke(
            initial_state,
            config=config
        )

        print("\nWorkflow result:")
        print(result)

    print("\nSAVE THIS REQUEST ID:")
    print(request_id)


def resume_request():

    request_id = input(
        "Enter request ID: "
    ).strip()

    config = {
        "configurable": {
            "thread_id": request_id
        }
    }

    with get_workflow_graph() as graph:

        snapshot = graph.get_state(config)

        if not snapshot.values:

            print("Request not found.")
            return

        print("\nRecovered state:")
        print(snapshot.values)

        if (
            snapshot.values.get("status")
            != "WAITING_FOR_HUMAN"
            or "human_approval" not in snapshot.next
        ):

            print(
                "Request is not awaiting approval."
            )
            return

        decision = input(
            "Approve leave? (yes/no): "
        ).strip().lower()

        if decision not in ("yes", "no"):

            print("Invalid decision.")
            return

        result = graph.invoke(
            Command(
                resume={
                    "approved": decision == "yes",
                    "reviewer_id": "M001",
                    "comments": "Manager reviewed"
                }
            ),
            config=config
        )

        print("\nFinal result:")
        print(result)


if __name__ == "__main__":

    print("1. Submit leave request")
    print("2. Resume existing request")

    choice = input("Select option: ").strip()

    if choice == "1":
        submit_request()

    elif choice == "2":
        resume_request()

    else:
        print("Invalid option.")