
import json
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from app.tools.leave_eligibility import check_leave_eligibility
from app.retrieval.retrieve_policy import retrieve

RETRIEVAL_DIR = Path(__file__).resolve().parents[1] / "retrieval"
sys.path.insert(0, str(RETRIEVAL_DIR))


load_dotenv()
client = OpenAI()

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_hr_policy",
            "description": (
                "Search company HR policy documents for "
                "leave rules, eligibility, notice periods, "
                "and approval requirements."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"}
                },
                "required": ["question"],
                "additionalProperties": False
            },
            "strict": True
        }
    },
    {
        "type": "function",
        "function": {
            "name": "check_leave_eligibility",
            "description": (
                "Check whether an employee has sufficient "
                "PTO balance and active employment status. "
                "Does not grant leave approval."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_id": {"type": "string"},
                    "requested_days": {"type": "integer"}
                },
                "required": ["employee_id", "requested_days"],
                "additionalProperties": False
            },
            "strict": True
        }
    }
]


def execute_tool(name, arguments):
    if name == "search_hr_policy":
        results = retrieve(arguments["question"], top_k=3)

        return [
            {
                "section": r["section"],
                "pages": r["pages"],
                "text": r["text"]
            }
            for r in results
        ]

    if name == "check_leave_eligibility":
        return check_leave_eligibility(
            arguments["employee_id"],
            arguments["requested_days"]
        )

    return {"error": "Unknown tool"}


def ask_assistant(question):
    messages = [
        {
            "role": "system",
            "content": (
                "You are an enterprise HR assistant. "
                "Use search_hr_policy for company-specific "
                "policy questions. Use check_leave_eligibility "
                "for employee-specific leave eligibility. "
                "For questions requiring both, call both tools. "
                "Use only tool results for company policy and "
                "employee facts. Never invent balances or rules. "
                "Policy placeholders such as [e.g., 5] are "
                "unconfirmed examples, not approved values. "
                "Sufficient leave balance does not establish "
                "policy compliance or manager approval. "
                "Cite the section and page of policy evidence."
            )
        },
        {
            "role": "user",
            "content": question
        }
    ]

    for step in range(4):
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            tools=TOOLS,
            tool_choice="auto"
        )

        message = response.choices[0].message
        messages.append(message)

        if not message.tool_calls:
            return message.content

        for tool_call in message.tool_calls:
            arguments = json.loads(
                tool_call.function.arguments
            )

            print(
                "TOOL CALLED:",
                tool_call.function.name,
                arguments
            )

            result = execute_tool(
                tool_call.function.name,
                arguments
            )

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(result)
            })

    return "Unable to complete the request within the tool-call limit."


if __name__ == "__main__":
    question = (
        "I am employee E101. I want to take 5 days "
        "of vacation next week. Do I have enough "
        "leave, and can I take it?"
    )

    print("\nQUESTION:", question)
    print("\nANSWER:", ask_assistant(question))
