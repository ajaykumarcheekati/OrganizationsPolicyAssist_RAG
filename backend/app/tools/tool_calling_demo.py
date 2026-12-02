import json
from dotenv import load_dotenv
from openai import OpenAI

from employee_service import get_employee_leave_balance

load_dotenv()
client = OpenAI()

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_employee_leave_balance",
            "description": (
                "Retrieve the current PTO leave balance "
                "for an employee using their employee ID."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_id": {
                        "type": "string",
                        "description": "Employee ID, such as E101"
                    }
                },
                "required": ["employee_id"],
                "additionalProperties": False
            },
            "strict": True
        }
    }
]


def ask_assistant(question):
    messages = [
        {
            "role": "system",
            "content": (
                "You are an HR assistant. "
                "Use the employee tool for employee-specific "
                "leave balances. Never invent balances. "
                "A balance is not approval for leave."
            )
        },
        {
            "role": "user",
            "content": question
        }
    ]

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        tools=tools,
        tool_choice="auto"
    )

    message = response.choices[0].message
    messages.append(message)

    if not message.tool_calls:
        return message.content

    for tool_call in message.tool_calls:
        if tool_call.function.name != "get_employee_leave_balance":
            raise ValueError("Unexpected tool")

        arguments = json.loads(
            tool_call.function.arguments
        )

        result = get_employee_leave_balance(
            arguments["employee_id"]
        )

        print("TOOL CALLED:", tool_call.function.name)
        print("ARGUMENTS:", arguments)
        print("TOOL RESULT:", result)

        messages.append({
            "role": "tool",
            "tool_call_id": tool_call.id,
            "content": json.dumps(result)
        })

    final_response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages
    )

    return final_response.choices[0].message.content


if __name__ == "__main__":
    question = (
         "What is PTO?"
    )

    print("\nQUESTION:", question)
    print("\nANSWER:", ask_assistant(question))
