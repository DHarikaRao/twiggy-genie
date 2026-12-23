import asyncio
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


MCP_URL = "https://twiggy-genie-api-oxq8.onrender.com/mcp"


async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        raise RuntimeError("TWIGGY_TOKEN environment variable is missing")

    headers = {
        "Authorization": f"Bearer {token}"
    }

    print("Connecting to deployed Twiggy Genie MCP server...")

    async with streamablehttp_client(
        MCP_URL,
        headers=headers,
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(
            read_stream,
            write_stream,
        ) as session:

            await session.initialize()

            print("\nMCP connection successful!")

            tools_result = await session.list_tools()

            print("\nAvailable MCP tools:")

            for tool in tools_result.tools:
                print(f"- {tool.name}")

            print("\nTesting search_restaurants...")

            result = await session.call_tool(
                "search_restaurants",
                {
                    "city": "Hyderabad",
                    "limit": 3,
                },
            )

            if result.isError:
                print("\nTool returned an error:")
                for item in result.content:
                    print(getattr(item, "text", str(item)))
                return

            print("\nRestaurant search response:")

            for item in result.content:
                print(getattr(item, "text", str(item)))

            print("\nREMOTE MCP TEST PASSED")


if __name__ == "__main__":
    asyncio.run(main())