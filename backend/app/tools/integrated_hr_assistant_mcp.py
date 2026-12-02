
import asyncio
import json
import sys

from dotenv import load_dotenv
from openai import AsyncOpenAI

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


load_dotenv()
client = AsyncOpenAI()

SYSTEM_PROMPT = (
    "For leave requests involving a specific number of days "
"and a proposed date, search the HR policy specifically "
"for advance notice requirements, scheduling restrictions, "
"and manager approval rules. "
"Do not conclude that a leave request can proceed merely "
"because the employee has sufficient PTO balance. "
"If the requested notice period conflicts with the policy, "
"explicitly explain that conflict using retrieved evidence. "
)


def convert_mcp_tools(mcp_tools):
    """Convert MCP tool definitions to OpenAI tool definitions."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.inputSchema,
            }
        }
        for tool in mcp_tools
    ]


def extract_tool_result(result):
    """Handle structured and text-based MCP responses."""
    if result.isError:
        return json.dumps({
            "error": "MCP tool execution failed",
            "details": [
                block.text
                for block in result.content
                if block.type == "text"
            ]
        })

    if result.structuredContent is not None:
        return json.dumps(result.structuredContent)

    return json.dumps([
        block.text
        for block in result.content
        if block.type == "text"
    ])


async def ask_assistant_mcp(question: str):

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server.hr_mcp_server"]
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:

            await session.initialize()

            # Discover MCP tools dynamically
            discovered = await session.list_tools()
            openai_tools = convert_mcp_tools(discovered.tools)

            print(
                "Discovered MCP tools:",
                [tool.name for tool in discovered.tools]
            )

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": question}
            ]

            for step in range(4):

                response = await client.chat.completions.create(
                    model="gpt-4o",
                    messages=messages,
                    tools=openai_tools,
                    tool_choice="auto"
                )

                message = response.choices[0].message
                messages.append(message)

                if not message.tool_calls:
                    return message.content

                for tool_call in message.tool_calls:

                    tool_name = tool_call.function.name
                    arguments = json.loads(
                        tool_call.function.arguments
                    )

                    print("MCP TOOL CALLED:", tool_name, arguments)

                    result = await session.call_tool(
                        tool_name,
                        arguments=arguments
                    )

                    if tool_name == "search_hr_policy":
                        print("\n--- RETRIEVED POLICY EVIDENCE ---")
                        print(extract_tool_result(result))
                        print("--- END EVIDENCE ---\n")

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": extract_tool_result(result)
                    })

            return (
                "Unable to complete the request "
                "within the tool-call limit."
            )


if __name__ == "__main__":

    question = (
        "I am employee E101. I want to take 5 days "
        "of vacation next week. Do I have enough "
        "leave, and can I take it?"
    )

    print("\nQUESTION:", question)

    answer = asyncio.run(ask_assistant_mcp(question))

    print("\nANSWER:", answer)
