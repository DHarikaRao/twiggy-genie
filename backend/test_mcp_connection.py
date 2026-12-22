
import asyncio
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def main():
    token = os.getenv("TWIGGY_TEST_TOKEN")

    if not token:
        raise RuntimeError(
            "TWIGGY_TEST_TOKEN is missing. "
            "Register the temporary test user first."
        )

    headers = {
        "Authorization": f"Bearer {token}",
    }

    print("Connecting to Twiggy Genie MCP server...")

    async with streamablehttp_client(
        "http://127.0.0.1:8000/mcp",
        headers=headers,
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(
            read_stream,
            write_stream,
        ) as session:

            initialization = await session.initialize()

            print("\nMCP initialization successful")
            print("Server:", initialization.serverInfo.name)
            print("Protocol:", initialization.protocolVersion)

            result = await session.list_tools()

            print("\nRegistered MCP tools:")

            for tool in result.tools:
                print(f"- {tool.name}: {tool.description}")

            expected_tools = {
                "search_restaurants",
                "get_menu",
                "add_to_cart",
                "view_cart",
                "preview_order",
                "place_order",
                "track_order",
                "cancel_order",
            }

            actual_tools = {
                tool.name for tool in result.tools
            }

            missing = expected_tools - actual_tools
            unexpected = actual_tools - expected_tools

            if missing:
                raise AssertionError(
                    f"Missing MCP tools: {sorted(missing)}"
                )

            if unexpected:
                raise AssertionError(
                    f"Unexpected MCP tools: {sorted(unexpected)}"
                )

            print("\nSUCCESS: All 8 expected MCP tools are registered.")


if __name__ == "__main__":
    asyncio.run(main())
