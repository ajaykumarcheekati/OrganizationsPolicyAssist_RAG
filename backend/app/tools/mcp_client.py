import os

from contextlib import asynccontextmanager

import httpx

from mcp.client.session import ClientSession
from mcp.client.streamable_http import (
    streamable_http_client,
)

from app.security.identity import create_identity_token


@asynccontextmanager
async def get_mcp_session(
    authenticated_employee_id: str
):
    mcp_url = os.getenv(
        "MCP_URL",
        "http://localhost:8001/mcp"
    )

    token = create_identity_token(
        authenticated_employee_id
    )

    async with httpx.AsyncClient(
        headers={
            "Authorization": f"Bearer {token}"
        },
        timeout=30.0
    ) as http_client:

        async with streamable_http_client(
            mcp_url,
            http_client=http_client,
        ) as (read, write, _):

            async with ClientSession(
                read, write
            ) as session:

                await session.initialize()

                yield session