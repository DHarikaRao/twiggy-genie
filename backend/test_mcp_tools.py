
import asyncio
import json
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


def parse_result(result, tool_name):
    if result.isError:
        raise RuntimeError(
            f"{tool_name} failed: {result.content}"
        )

    for item in result.content:
        if hasattr(item, "text"):
            try:
                return json.loads(item.text)
            except json.JSONDecodeError:
                pass

    raise RuntimeError(
        f"{tool_name} returned invalid JSON: {result.content}"
    )


async def call_tool(session, name, arguments=None):
    result = await session.call_tool(
        name,
        arguments or {},
    )
    return parse_result(result, name)


async def main():
    token = os.getenv("TWIGGY_TEST_TOKEN")

    if not token:
        raise RuntimeError("TWIGGY_TEST_TOKEN is missing.")

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        "http://127.0.0.1:8000/mcp",
        headers=headers,
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(
            read_stream,
            write_stream,
        ) as session:

            await session.initialize()

            # 1. Search restaurants
            print("\n1. Testing search_restaurants")

            search_data = await call_tool(
                session,
                "search_restaurants",
                {
                    "city": "Hyderabad",
                    "limit": 3,
                },
            )

            restaurants = search_data.get("restaurants", [])

            if not restaurants:
                raise AssertionError("No restaurants returned.")

            restaurant = restaurants[0]
            print("Restaurant:", restaurant["name"])

            # 2. Retrieve menu
            print("\n2. Testing get_menu")

            menu_data = await call_tool(
                session,
                "get_menu",
                {
                    "restaurant_id": restaurant["id"],
                },
            )

            if menu_data.get("success") is False:
                raise RuntimeError(f"Menu error: {menu_data}")

            print("Menu retrieved successfully.")

            # 3. Inspect existing cart
            print("\n3. Testing view_cart")

            cart_data = await call_tool(
                session,
                "view_cart",
            )

            # Add a vegetarian dish only if the cart is empty.
            if not cart_data.get("items"):
                print("Cart is empty. Adding a vegetarian dish.")

                vegetarian_dishes = [
                    dish
                    for dish in restaurant.get("dishes", [])
                    if dish.get("veg_type") == "veg"
                ]

                if not vegetarian_dishes:
                    raise AssertionError(
                        "No vegetarian dish found."
                    )

                dish = vegetarian_dishes[0]

                add_data = await call_tool(
                    session,
                    "add_to_cart",
                    {
                        "dish_id": dish["id"],
                        "quantity": 1,
                    },
                )

                if add_data.get("success") is False:
                    raise RuntimeError(
                        f"Cart addition failed: {add_data}"
                    )

                print("Added:", dish["name"])

                cart_data = await call_tool(
                    session,
                    "view_cart",
                )

            if not cart_data.get("items"):
                raise AssertionError("Cart is still empty.")

            print("Cart total:", cart_data["total_amount"])

            # 4. Preview order
            print("\n4. Testing preview_order")

            preview = await call_tool(
                session,
                "preview_order",
            )

            if preview.get("success") is False:
                raise RuntimeError(
                    "Order preview failed: "
                    f"{preview.get('code')} - "
                    f"{preview.get('error')}"
                )

            confirmation_id = preview.get("confirmation_id")

            if not confirmation_id:
                raise AssertionError(
                    "Preview did not return confirmation_id."
                )

            print("Confirmation created.")
            print("Total:", preview["total_amount"])
            print(
                "Estimated delivery:",
                preview["estimated_delivery_minutes"],
                "minutes",
            )
            print("High value:", preview["high_value"])

            # Do not place an order requiring separate approval.
            if preview["high_value"]:
                print(
                    "\nSTOP: This order exceeds ₹2,000. "
                    "Separate explicit confirmation is required."
                )
                return

            # 5. Verify invalid confirmation is rejected
            print("\n5. Testing invalid confirmation")

            invalid_result = await call_tool(
                session,
                "place_order",
                {
                    "confirmation_id": "invalid-test-confirmation",
                    "confirm_high_value": False,
                },
            )

            if (
                invalid_result.get("success") is not False
                or invalid_result.get("code") != "INVALID_CONFIRMATION"
            ):
                raise AssertionError(
                    "Invalid confirmation was not rejected correctly: "
                    f"{invalid_result}"
                )

            print("Invalid confirmation correctly rejected.")

            # 6. Place order using the valid preview confirmation
            print("\n6. Testing place_order")

            order_result = await call_tool(
                session,
                "place_order",
                {
                    "confirmation_id": confirmation_id,
                    "confirm_high_value": False,
                },
            )

            if order_result.get("success") is False:
                raise RuntimeError(
                    f"Order placement failed: {order_result}"
                )

            order_id = order_result.get("order_id")

            if not order_id:
                raise AssertionError(
                    "Order placement did not return order_id."
                )

            print("Order placed:", order_id)
            print("Status:", order_result["status"])

            # 7. Track order
            print("\n7. Testing track_order")

            tracking = await call_tool(
                session,
                "track_order",
                {
                    "order_id": order_id,
                },
            )

            if tracking.get("success") is False:
                raise RuntimeError(
                    f"Order tracking failed: {tracking}"
                )

            if tracking.get("status") != "PLACED":
                raise AssertionError(
                    f"Unexpected initial order status: {tracking}"
                )

            print("Order tracked successfully.")
            print("Current status:", tracking["status"])

            # 8. Cancel test order
            print("\n8. Testing cancel_order")

            cancellation = await call_tool(
                session,
                "cancel_order",
                {
                    "order_id": order_id,
                },
            )

            if cancellation.get("success") is False:
                raise RuntimeError(
                    f"Order cancellation failed: {cancellation}"
                )

            if cancellation.get("status") != "CANCELLED":
                raise AssertionError(
                    f"Order was not cancelled: {cancellation}"
                )

            print("Order cancelled successfully.")

            print(
                "\nSUCCESS: All MCP commerce and order lifecycle "
                "operations passed."
            )


if __name__ == "__main__":
    asyncio.run(main())
