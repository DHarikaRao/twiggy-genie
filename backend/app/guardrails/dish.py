
from app.services.profile_normalizer import (
    normalize_diet,
    normalize_allergens,
)

ALLOWED_DISH_TYPES = {"veg", "egg", "nonveg"}


def _normalize_allergen_list(value):
    if not isinstance(value, list):
        raise ValueError("Allergens must be a list")

    if not all(isinstance(item, str) for item in value):
        raise ValueError("Every allergen must be a string")

    return normalize_allergens(value)


def check_dish(user, dish, restaurant) -> list[str]:
    """Return reasons why a dish is unsafe or unavailable."""

    reasons = []

    if user is None:
        return ["User information is unavailable"]

    if dish is None:
        return ["Dish information is unavailable"]

    # Restaurant availability
    if restaurant is None:
        reasons.append("Restaurant information is unavailable")
    elif not getattr(restaurant, "is_open", False):
        reasons.append("Restaurant is currently closed")

    # Diet validation
    try:
        diet = normalize_diet(user.diet)
    except (ValueError, AttributeError, TypeError):
        reasons.append("Unsupported or invalid diet preference")
        diet = None

    # Dish category validation
    dish_type = (getattr(dish, "veg_type", None) or "").strip().lower()

    if dish_type not in ALLOWED_DISH_TYPES:
        reasons.append("Dish has an unsupported food category")

    # Diet restrictions
    if diet == "veg" and dish_type != "veg":
        reasons.append("Dish does not meet vegetarian requirements")

    elif diet == "jain":
        if dish_type != "veg":
            reasons.append("Dish does not meet Jain dietary requirements")
        elif not getattr(dish, "jain_friendly", False):
            reasons.append("Dish is not marked as Jain-friendly")

    elif diet == "eggetarian":
        if dish_type not in {"veg", "egg"}:
            reasons.append("Dish does not meet eggetarian requirements")

    # Allergen restrictions
    try:
        user_allergens = _normalize_allergen_list(user.allergens)
        dish_allergens = _normalize_allergen_list(dish.allergens)

        matching = sorted(set(user_allergens) & set(dish_allergens))

        for allergen in matching:
            reasons.append(f"Contains allergen: {allergen}")

    except (ValueError, AttributeError, TypeError):
        reasons.append("Unable to verify allergen information")

    return reasons
