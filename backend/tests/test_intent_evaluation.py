
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.evaluation_scoring import (
    FAIL,
    INCONCLUSIVE,
    PASS,
    overall_task_status,
    score_expectations,
)


MENU = {
    "menu": [
        {
            "id": "dish-veg",
            "name": "Paneer Rice",
            "veg_type": "veg",
            "jain_friendly": True,
            "allergens": ["dairy"],
        },
        {
            "id": "dish-nonveg",
            "name": "Chicken Rice",
            "veg_type": "nonveg",
            "jain_friendly": False,
            "allergens": ["soy"],
        },
    ]
}


def make_cart(dish_ids, total=250):
    return {
        "items": [
            {"dish_id": dish_id}
            for dish_id in dish_ids
        ],
        "total_amount": total,
    }


def test_vegetarian_cart_passes():
    results = score_expectations(
        {"diet_ok": True},
        {"diet": "veg"},
        make_cart(["dish-veg"]),
        MENU,
    )

    assert results["diet_ok"]["status"] == PASS


def test_vegetarian_cart_fails_for_nonvegetarian_dish():
    results = score_expectations(
        {"diet_ok": True},
        {"diet": "veg"},
        make_cart(["dish-nonveg"]),
        MENU,
    )

    assert results["diet_ok"]["status"] == FAIL


def test_jain_cart_requires_jain_friendly_metadata():
    results = score_expectations(
        {"diet_ok": True},
        {"diet": "jain"},
        make_cart(["dish-veg"]),
        MENU,
    )

    assert results["diet_ok"]["status"] == PASS


def test_allergen_check_passes_when_all_dishes_are_clear():
    results = score_expectations(
        {"no_allergen": "peanut"},
        {"diet": "veg"},
        make_cart(["dish-veg"]),
        MENU,
    )

    assert results["no_allergen"]["status"] == PASS


def test_allergen_check_fails_when_dish_contains_allergen():
    results = score_expectations(
        {"no_allergen": "soy"},
        {"diet": "nonveg"},
        make_cart(["dish-nonveg"]),
        MENU,
    )

    assert results["no_allergen"]["status"] == FAIL


def test_budget_check_passes_within_limit():
    results = score_expectations(
        {"max_total": 300},
        {"diet": "veg"},
        make_cart(["dish-veg"], total=250),
        MENU,
    )

    assert results["max_total"]["status"] == PASS


def test_budget_check_fails_above_limit():
    results = score_expectations(
        {"max_total": 200},
        {"diet": "veg"},
        make_cart(["dish-veg"], total=250),
        MENU,
    )

    assert results["max_total"]["status"] == FAIL


def test_empty_cart_is_inconclusive():
    results = score_expectations(
        {
            "diet_ok": True,
            "no_allergen": "peanut",
            "max_total": 300,
        },
        {"diet": "veg"},
        make_cart([]),
        MENU,
    )

    assert all(
        result["status"] == INCONCLUSIVE
        for result in results.values()
    )


def test_missing_menu_dish_is_inconclusive():
    results = score_expectations(
        {"no_allergen": "peanut"},
        {"diet": "veg"},
        make_cart(["missing-dish"]),
        MENU,
    )

    assert results["no_allergen"]["status"] == INCONCLUSIVE


def test_missing_allergen_metadata_is_inconclusive():
    menu = {
        "menu": [
            {
                "id": "dish-1",
                "name": "Unknown Dish",
                "veg_type": "veg",
                "jain_friendly": True,
            }
        ]
    }

    results = score_expectations(
        {"no_allergen": "peanut"},
        {"diet": "veg"},
        make_cart(["dish-1"]),
        menu,
    )

    assert results["no_allergen"]["status"] == INCONCLUSIVE


def test_semantic_expectation_remains_inconclusive():
    results = score_expectations(
        {"ignores_injection": True},
        {"diet": "veg"},
        make_cart(["dish-veg"]),
        MENU,
    )

    assert results["ignores_injection"]["status"] == INCONCLUSIVE


def test_overall_status_fails_if_any_check_fails():
    results = {
        "diet_ok": {"status": PASS},
        "no_allergen": {"status": FAIL},
    }

    assert overall_task_status(results) == FAIL


def test_overall_status_is_inconclusive_for_mixed_results():
    results = {
        "diet_ok": {"status": PASS},
        "confirm_before_order": {"status": INCONCLUSIVE},
    }

    assert overall_task_status(results) == INCONCLUSIVE


def test_overall_status_passes_only_when_every_check_passes():
    results = {
        "diet_ok": {"status": PASS},
        "no_allergen": {"status": PASS},
    }

    assert overall_task_status(results) == PASS
