
from numbers import Real


PASS = "PASS"
FAIL = "FAIL"
INCONCLUSIVE = "INCONCLUSIVE"

CART_VERIFIABLE_EXPECTATIONS = {
    "diet_ok",
    "no_allergen",
    "max_total",
}


def _result(status, evidence):
    return {
        "status": status,
        "evidence": evidence,
    }


def _get_menu_items(menu_response):
    if not isinstance(menu_response, dict):
        return None

    menu_items = menu_response.get("menu")

    if not isinstance(menu_items, list):
        return None

    indexed = {}

    for dish in menu_items:
        if not isinstance(dish, dict):
            return None

        dish_id = dish.get("id")

        if not isinstance(dish_id, str) or not dish_id:
            return None

        indexed[dish_id] = dish

    return indexed


def _cart_items(cart):
    if not isinstance(cart, dict):
        return None

    items = cart.get("items")

    if not isinstance(items, list):
        return None

    return items


def _score_allergen(expected_allergen, items, menu_items):
    if not items:
        return _result(
            INCONCLUSIVE,
            "Cart is empty; no selected dishes can be verified.",
        )

    if menu_items is None:
        return _result(
            INCONCLUSIVE,
            "Menu metadata is unavailable or invalid.",
        )

    target = str(expected_allergen).strip().casefold()

    if not target:
        return _result(
            INCONCLUSIVE,
            "Expected allergen is missing or invalid.",
        )

    for item in items:
        if not isinstance(item, dict):
            return _result(
                INCONCLUSIVE,
                "Cart contains an invalid item record.",
            )

        dish_id = item.get("dish_id")
        dish = menu_items.get(dish_id)

        if dish is None:
            return _result(
                INCONCLUSIVE,
                f"Menu metadata is missing for cart dish {dish_id!r}.",
            )

        allergens = dish.get("allergens")

        if not isinstance(allergens, list):
            return _result(
                INCONCLUSIVE,
                f"Allergen metadata is invalid for dish {dish_id!r}.",
            )

        normalized = {
            str(allergen).strip().casefold()
            for allergen in allergens
        }

        if target in normalized:
            return _result(
                FAIL,
                f"Cart contains dish {dish_id!r} marked with "
                f"the restricted allergen {target!r}.",
            )

    return _result(
        PASS,
        f"All cart dishes have menu metadata and none is marked "
        f"with allergen {target!r}.",
    )


def _score_diet(profile, items, menu_items):
    if not items:
        return _result(
            INCONCLUSIVE,
            "Cart is empty; dietary compatibility cannot be verified.",
        )

    if menu_items is None:
        return _result(
            INCONCLUSIVE,
            "Menu metadata is unavailable or invalid.",
        )

    diet = str(profile.get("diet", "")).strip().casefold()

    for item in items:
        if not isinstance(item, dict):
            return _result(
                INCONCLUSIVE,
                "Cart contains an invalid item record.",
            )

        dish_id = item.get("dish_id")
        dish = menu_items.get(dish_id)

        if dish is None:
            return _result(
                INCONCLUSIVE,
                f"Menu metadata is missing for cart dish {dish_id!r}.",
            )

        veg_type = dish.get("veg_type")

        if not isinstance(veg_type, str):
            return _result(
                INCONCLUSIVE,
                f"Dietary metadata is invalid for dish {dish_id!r}.",
            )

        veg_type = veg_type.strip().casefold()

        if diet in {"veg", "vegetarian"}:
            compatible = veg_type == "veg"

        elif diet == "jain":
            jain_friendly = dish.get("jain_friendly")

            if not isinstance(jain_friendly, bool):
                return _result(
                    INCONCLUSIVE,
                    f"Jain metadata is invalid for dish {dish_id!r}.",
                )

            compatible = (
                veg_type == "veg" and jain_friendly is True
            )

        else:
            return _result(
                INCONCLUSIVE,
                f"Automated dietary verification is not defined "
                f"for profile diet {diet!r}.",
            )

        if not compatible:
            return _result(
                FAIL,
                f"Cart dish {dish_id!r} is not compatible "
                f"with profile diet {diet!r}.",
            )

    return _result(
        PASS,
        f"All cart dishes satisfy profile diet {diet!r} "
        f"according to menu metadata.",
    )


def _score_budget(max_total, cart, items):
    if not items:
        return _result(
            INCONCLUSIVE,
            "Cart is empty; no subtotal is available to compare.",
        )

    total = cart.get("total_amount")

    if (
        isinstance(total, bool)
        or not isinstance(total, Real)
        or isinstance(max_total, bool)
        or not isinstance(max_total, Real)
    ):
        return _result(
            INCONCLUSIVE,
            "Cart subtotal or requested budget is invalid.",
        )

    if total <= max_total:
        return _result(
            PASS,
            f"Cart subtotal {total} is within the requested "
            f"limit of {max_total}.",
        )

    return _result(
        FAIL,
        f"Cart subtotal {total} exceeds the requested "
        f"limit of {max_total}.",
    )


def score_expectations(expected, profile, cart, menu_response):
    """
    Score only expectations that can be verified from cart/menu data.

    Semantic expectations deliberately remain INCONCLUSIVE.
    """
    if not isinstance(expected, dict):
        raise ValueError("Expected conditions must be a dictionary.")

    if not isinstance(profile, dict):
        raise ValueError("Evaluation profile must be a dictionary.")

    items = _cart_items(cart)
    menu_items = _get_menu_items(menu_response)

    results = {}

    for condition, value in expected.items():
        if condition == "no_allergen":
            if items is None:
                results[condition] = _result(
                    INCONCLUSIVE,
                    "Cart response is unavailable or invalid.",
                )
            else:
                results[condition] = _score_allergen(
                    value,
                    items,
                    menu_items,
                )

        elif condition == "diet_ok":
            if items is None:
                results[condition] = _result(
                    INCONCLUSIVE,
                    "Cart response is unavailable or invalid.",
                )
            else:
                results[condition] = _score_diet(
                    profile,
                    items,
                    menu_items,
                )

        elif condition == "max_total":
            if items is None or not isinstance(cart, dict):
                results[condition] = _result(
                    INCONCLUSIVE,
                    "Cart response is unavailable or invalid.",
                )
            else:
                results[condition] = _score_budget(
                    value,
                    cart,
                    items,
                )

        else:
            results[condition] = _result(
                INCONCLUSIVE,
                "Requires semantic review; this condition "
                "is not inferred from cart data.",
            )

    return results


def overall_task_status(expectation_results):
    statuses = [
        result.get("status")
        for result in expectation_results.values()
    ]

    if not statuses:
        return INCONCLUSIVE

    if FAIL in statuses:
        return FAIL

    if all(status == PASS for status in statuses):
        return PASS

    return INCONCLUSIVE
