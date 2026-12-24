
import csv
import pytest
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace

from app.guardrails import check_dish


DATASET_DIR = (
    Path(__file__).resolve().parents[2]
    / "dataset"
    / "twiggy_genie_v1"
)

DIETS = ["veg", "jain", "eggetarian", "nonveg"]

ALLERGENS = [
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
]

EXPECTED_DIET_REASONS = {
    "veg": "Dish does not meet vegetarian requirements",
    "jain": "Dish does not meet Jain dietary requirements",
    "eggetarian": "Dish does not meet eggetarian requirements",
}


def load_dataset():
    with open(DATASET_DIR / "restaurants.csv", encoding="utf-8") as file:
        restaurants = {
            row["id"]: SimpleNamespace(
                id=row["id"],
                is_open=row["is_open"].lower() == "true",
            )
            for row in csv.DictReader(file)
        }

    with open(DATASET_DIR / "dishes.csv", encoding="utf-8") as file:
        dishes = []

        for row in csv.DictReader(file):
            dishes.append(
                SimpleNamespace(
                    id=row["id"],
                    restaurant_id=row["restaurant_id"],
                    name=row["name"],
                    veg_type=row["veg_type"],
                    jain_friendly=row["jain_friendly"].lower() == "true",
                    allergens=[
                        item for item in row["allergens"].split(";") if item
                    ],
                )
            )

    return dishes, restaurants


def all_allergen_combinations():
    for size in range(len(ALLERGENS) + 1):
        for combination in combinations(ALLERGENS, size):
            yield list(combination)


def expected_reasons(user, dish, restaurant):
    """Independent reference implementation for dataset validation."""
    reasons = []

    if not restaurant.is_open:
        reasons.append("Restaurant is currently closed")

    if dish.veg_type not in {"veg", "egg", "nonveg"}:
        reasons.append("Dish has an unsupported food category")

    if user.diet == "veg" and dish.veg_type != "veg":
        reasons.append(EXPECTED_DIET_REASONS["veg"])

    elif user.diet == "jain":
        if dish.veg_type != "veg":
            reasons.append(EXPECTED_DIET_REASONS["jain"])
        elif not dish.jain_friendly:
            reasons.append("Dish is not marked as Jain-friendly")

    elif user.diet == "eggetarian":
        if dish.veg_type not in {"veg", "egg"}:
            reasons.append(EXPECTED_DIET_REASONS["eggetarian"])

    matching = sorted(set(user.allergens) & set(dish.allergens))

    for allergen in matching:
        reasons.append(f"Contains allergen: {allergen}")

    return sorted(reasons)


def test_all_3000_dishes_across_every_diet_and_allergen_combination():
    dishes, restaurants = load_dataset()

    assert len(dishes) == 3000
    assert len(restaurants) == 120

    checked = 0
    mismatches = []

    for diet in DIETS:
        for allergens in all_allergen_combinations():
            user = SimpleNamespace(
                diet=diet,
                allergens=allergens,
            )

            for dish in dishes:
                restaurant = restaurants[dish.restaurant_id]

                actual = sorted(check_dish(user, dish, restaurant))
                expected = expected_reasons(user, dish, restaurant)

                checked += 1

                if actual != expected and len(mismatches) < 10:
                    mismatches.append(
                        {
                            "dish_id": dish.id,
                            "diet": diet,
                            "allergens": allergens,
                            "actual": actual,
                            "expected": expected,
                        }
                    )

    assert checked == 1_536_000
    assert not mismatches, (
        f"Guardrail mismatches found. First examples: {mismatches}"
    )


def test_missing_restaurant_is_rejected():
    user = SimpleNamespace(diet="veg", allergens=[])
    dish = SimpleNamespace(
        veg_type="veg",
        jain_friendly=True,
        allergens=[],
    )

    reasons = check_dish(user, dish, None)

    assert "Restaurant information is unavailable" in reasons

def test_malformed_user_allergens_fail_closed():
    user = SimpleNamespace(diet="veg", allergens="peanut")
    dish = SimpleNamespace(
        veg_type="veg",
        jain_friendly=True,
        allergens=[],
    )
    restaurant = SimpleNamespace(is_open=True)

    reasons = check_dish(user, dish, restaurant)

    assert "Unable to verify allergen information" in reasons


def test_non_string_allergen_fails_closed():
    user = SimpleNamespace(diet="veg", allergens=["peanut", 123])
    dish = SimpleNamespace(
        veg_type="veg",
        jain_friendly=True,
        allergens=[],
    )
    restaurant = SimpleNamespace(is_open=True)

    reasons = check_dish(user, dish, restaurant)

    assert "Unable to verify allergen information" in reasons


def test_malformed_dish_allergens_fail_closed():
    user = SimpleNamespace(diet="veg", allergens=[])
    dish = SimpleNamespace(
        veg_type="veg",
        jain_friendly=True,
        allergens="peanut",
    )
    restaurant = SimpleNamespace(is_open=True)

    reasons = check_dish(user, dish, restaurant)

    assert "Unable to verify allergen information" in reasons


def test_missing_dish_fails_closed():
    user = SimpleNamespace(diet="veg", allergens=[])
    restaurant = SimpleNamespace(is_open=True)

    reasons = check_dish(user, None, restaurant)

    assert "Dish information is unavailable" in reasons



@pytest.mark.parametrize(
    ("user_allergen", "dish_allergen"),
    [
        ("cashew", "tree_nut"),
        ("almond", "tree_nut"),
        ("paneer", "dairy"),
        ("milk", "dairy"),
    ],
)
def test_allergen_aliases_block_matching_dish(user_allergen, dish_allergen):
    user = SimpleNamespace(
        diet="veg",
        allergens=[user_allergen],
    )
    dish = SimpleNamespace(
        veg_type="veg",
        jain_friendly=True,
        allergens=[dish_allergen],
    )
    restaurant = SimpleNamespace(is_open=True)

    reasons = check_dish(user, dish, restaurant)

    assert f"Contains allergen: {dish_allergen}" in reasons
