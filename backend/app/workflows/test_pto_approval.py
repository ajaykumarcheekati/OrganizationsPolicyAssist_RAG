import uuid

from langgraph.types import Command

from app.workflows.pto_approval_workflow import graph
from langgraph.checkpoint.memory import InMemorySaver


from app.workflows.pto_approval_workflow import (
    create_graph
)

graph = create_graph(InMemorySaver())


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


print("\n--- START WORKFLOW ---")

result = graph.invoke(
    initial_state,
    config=config
)

print(result)


print("\n--- CHECKPOINT STATE ---")

snapshot = graph.get_state(config)

print("Current state:", snapshot.values)
print("Next nodes:", snapshot.next)


decision = input(
    "\nApprove leave? (yes/no): "
).strip().lower()

if decision not in ("yes", "no"):
    raise ValueError("Invalid decision")


print("\n--- RESUME WORKFLOW ---")

result = graph.invoke(
    Command(
        resume={
            "approved": decision == "yes",
            "reviewer_id": "M001",
            "comments": "Reviewed by manager"
        }
    ),
    config=config
)

print(result)


print("\n--- FINAL STATE ---")

snapshot = graph.get_state(config)

print(snapshot.values)
print("Next nodes:", snapshot.next)