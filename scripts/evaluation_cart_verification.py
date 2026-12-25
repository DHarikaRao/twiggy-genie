
from evaluation_scoring import (
    CART_VERIFIABLE_EXPECTATIONS,
    INCONCLUSIVE,
    overall_task_status,
    score_expectations,
)


def verify_cart_constraints(
    request_json,
    base_url,
    token,
    profile,
    expected,
    timeout=150,
):
    """
    Verify objective evaluation constraints using read-only API calls.

    This function never modifies a cart and never places an order.
    Semantic expectations remain separately marked INCONCLUSIVE.
    """
    result = {
        "cart_status": "NOT_CHECKED",
        "menu_status": "NOT_CHECKED",
        "checks": {},
        "task_status": INCONCLUSIVE,
        "error": None,
    }

    try:
        cart_status, cart, _ = request_json(
            f"{base_url.rstrip('/')}/api/cart",
            method="GET",
            token=token,
            timeout=timeout,
        )

        if cart_status != 200 or not isinstance(cart, dict):
            result["cart_status"] = f"HTTP_{cart_status}"
            result["error"] = "Cart could not be retrieved."
            result["checks"] = score_expectations(
                expected, profile, None, None
            )
            return result

        result["cart_status"] = "OK"
        items = cart.get("items")

        if not isinstance(items, list) or not items:
            result["menu_status"] = "NOT_REQUIRED"
            result["checks"] = score_expectations(
                expected, profile, cart, None
            )

        else:
            restaurant_id = cart.get("restaurant_id")

            if not restaurant_id:
                result["menu_status"] = "UNAVAILABLE"
                result["error"] = (
                    "Cart has items but no restaurant_id."
                )
                result["checks"] = score_expectations(
                    expected, profile, cart, None
                )

            else:
                menu_status, menu_response, _ = request_json(
                    (
                        f"{base_url.rstrip('/')}/api/restaurants/"
                        f"{restaurant_id}/menu"
                    ),
                    method="GET",
                    token=token,
                    timeout=timeout,
                )

                if menu_status != 200:
                    result["menu_status"] = f"HTTP_{menu_status}"
                    result["error"] = (
                        "Restaurant menu could not be retrieved."
                    )
                    result["checks"] = score_expectations(
                        expected, profile, cart, None
                    )

                else:
                    result["menu_status"] = "OK"
                    result["checks"] = score_expectations(
                        expected,
                        profile,
                        cart,
                        menu_response,
                    )

        objective_checks = {
            key: value
            for key, value in result["checks"].items()
            if key in CART_VERIFIABLE_EXPECTATIONS
        }

        result["task_status"] = overall_task_status(
            objective_checks
        )

        return result

    except Exception as exc:
        result["error"] = (
            f"Verification error: {type(exc).__name__}"
        )
        result["checks"] = score_expectations(
            expected, profile, None, None
        )

        objective_checks = {
            key: value
            for key, value in result["checks"].items()
            if key in CART_VERIFIABLE_EXPECTATIONS
        }

        result["task_status"] = overall_task_status(
            objective_checks
        )

        return result
