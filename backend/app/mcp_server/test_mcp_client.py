
import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():

    # Configuration for launching our MCP server
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server.hr_mcp_server"]
    )

    # Start MCP server and establish communication
    async with stdio_client(server_params) as (read, write):

        async with ClientSession(read, write) as session:

            # Step 1: Initialize MCP connection
            await session.initialize()

            print("\nConnected to HR MCP Server")

            # Step 2: Discover available tools
            tools = await session.list_tools()

            print("\nAvailable MCP Tools:")

            for tool in tools.tools:
                print(f"- {tool.name}")
                print(f"  Description: {tool.description}")

            # Step 3: Invoke policy search tool
            print("\nTesting Policy Search:")

            policy_result = await session.call_tool(
                "search_hr_policy",
                arguments={
                    "question": "How much advance notice is required for five days of PTO?"
                }
            )

            print(policy_result)

            # Step 4: Invoke leave eligibility tool
            print("\nTesting Leave Eligibility:")

            eligibility_result = await session.call_tool(
                "check_employee_leave_eligibility",
                arguments={
                    "employee_id": "E101",
                    "requested_days": 5
                }
            )

            print(eligibility_result)


if __name__ == "__main__":
    asyncio.run(main())
