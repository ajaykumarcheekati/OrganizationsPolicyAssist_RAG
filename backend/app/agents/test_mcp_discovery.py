import asyncio

from dotenv import load_dotenv

load_dotenv()

from app.tools.mcp_client import get_mcp_session


async def main():

    async with get_mcp_session("E101") as session:

        discovered = await session.list_tools()

        for tool in discovered.tools:

            print("\nTool:", tool.name)

            print("Description:", tool.description)

            print("Schema:", tool.inputSchema)


if __name__ == "__main__":
    asyncio.run(main())