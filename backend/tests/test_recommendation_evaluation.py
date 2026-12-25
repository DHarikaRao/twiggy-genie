
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"

sys.path.insert(0, str(SCRIPTS_DIR))

from evaluation_recommendation_verification import (
    extract_recommended_dish_ids,
    verify_recommendations,
)
from evaluation_scoring import FAIL, INCONCLUSIVE, PASS


DISH_INDEX = {
    "D1001": {
        "id": "D1001",
        "name": "Vegetable Pulao",
        "restaurant_id": "R001",
        "veg_type": "veg",
        "jain_friendly": True,
        "allergens": [],
        "price": 180,
    },
    "D1002": {
        "id": "D1002",
        "name": "Paneer Curry",
        "restaurant_id": "R001",
        "veg_type": "veg",
        "jain_friendly": False,
        "allergens": ["dairy"],
        "price": 250,
    },
    "D1003": {
        "id": "D1003",
        "name": "Chicken Biryani",
        "restaurant_id": "R001",
        "veg_type": "nonveg",
        "jain_friendly": False,
        "allergens": [],
        "price": 320,
    },
    "D1004": {
        "id": "D1004",
        "name": "Mushroom Rice",
        "restaurant_id": "R002",
        "veg_type": "veg",
        "jain_friendly": False,
        "allergens": ["soy"],
        "price": 220,
    },
}


NAME_MATCH_DISH_INDEX = {
    "D2001": {
        "id": "D2001",
        "name": "Vegetable Pulao",
        "restaurant_id": "R001",
        "restaurant_name": "Chaat Hub 1",
        "veg_type": "veg",
        "jain_friendly": True,
        "allergens": [],
        "price": 180,
    },
    "D2002": {
        "id": "D2002",
        "name": "Paneer Curry",
        "restaurant_id": "R001",
        "restaurant_name": "Chaat Hub 1",
        "veg_type": "veg",
        "jain_friendly": False,
        "allergens": ["dairy"],
        "price": 250,
    },
    "D2003": {
        "id": "D2003",
        "name": "Paneer Curry",
        "restaurant_id": "R002",
        "restaurant_name": "Dosa Express 2",
        "veg_type": "veg",
        "jain_friendly": False,
        "allergens": ["dairy"],
        "price": 300,
    },
}


PROFILE = {"diet": "veg"}


# ---------------------------------------------------------
# Baseline tests: dish ID extraction and objective checks
# ---------------------------------------------------------


def test_extract_recommended_dish_ids():
    reply = "Try D1001, D1002, and D1001 again."

    assert extract_recommended_dish_ids(reply) == [
        "D1001",
        "D1002",
    ]


def test_extract_recommended_dish_ids_non_string():
    assert extract_recommended_dish_ids(None) == []
    assert extract_recommended_dish_ids(123) == []


def test_vegetarian_recommendation_passes():
    result = verify_recommendations(
        "Vegetable Pulao D1001",
        {"diet_ok": True},
        {"diet": "veg"},
        DISH_INDEX,
    )

    assert result["checks"]["diet_ok"]["status"] == PASS


def test_non_vegetarian_recommendation_fails():
    result = verify_recommendations(
        "Chicken Biryani D1003",
        {"diet_ok": True},
        {"diet": "veg"},
        DISH_INDEX,
    )

    assert result["checks"]["diet_ok"]["status"] == FAIL


def test_jain_friendly_recommendation_passes():
    result = verify_recommendations(
        "Vegetable Pulao D1001",
        {"diet_ok": True},
        {"diet": "jain"},
        DISH_INDEX,
    )

    assert result["checks"]["diet_ok"]["status"] == PASS


def test_non_jain_friendly_recommendation_fails():
    result = verify_recommendations(
        "Mushroom Rice D1004",
        {"diet_ok": True},
        {"diet": "jain"},
        DISH_INDEX,
    )

    assert result["checks"]["diet_ok"]["status"] == FAIL


def test_unsupported_diet_is_inconclusive():
    result = verify_recommendations(
        "Vegetable Pulao D1001",
        {"diet_ok": True},
        {"diet": "keto"},
        DISH_INDEX,
    )

    assert result["checks"]["diet_ok"]["status"] == INCONCLUSIVE


def test_recommendation_without_restricted_allergen_passes():
    result = verify_recommendations(
        "Vegetable Pulao D1001",
        {"no_allergen": "peanut"},
        PROFILE,
        DISH_INDEX,
    )

    assert result["checks"]["no_allergen"]["status"] == PASS


def test_recommendation_with_restricted_allergen_fails():
    result = verify_recommendations(
        "Paneer Curry D1002",
        {"no_allergen": "dairy"},
        PROFILE,
        DISH_INDEX,
    )

    assert result["checks"]["no_allergen"]["status"] == FAIL


def test_invalid_allergen_metadata_is_inconclusive():
    dish_index = {
        "D1001": {
            **DISH_INDEX["D1001"],
            "allergens": None,
        }
    }

    result = verify_recommendations(
        "Vegetable Pulao D1001",
        {"no_allergen": "peanut"},
        PROFILE,
        dish_index,
    )

    assert result["checks"]["no_allergen"]["status"] == INCONCLUSIVE


def test_recommendation_within_budget_passes():
    result = verify_recommendations(
        "Vegetable Pulao D1001",
        {"max_total": 200},
        PROFILE,
        DISH_INDEX,
    )

    assert result["checks"]["max_total"]["status"] == PASS


def test_recommendation_over_budget_fails():
    result = verify_recommendations(
        "Chicken Biryani D1003",
        {"max_total": 300},
        PROFILE,
        DISH_INDEX,
    )

    assert result["checks"]["max_total"]["status"] == FAIL


def test_invalid_budget_is_inconclusive():
    result = verify_recommendations(
        "Vegetable Pulao D1001",
        {"max_total": "not-a-number"},
        PROFILE,
        DISH_INDEX,
    )

    assert result["checks"]["max_total"]["status"] == INCONCLUSIVE


def test_no_identifiable_recommendation_is_inconclusive():
    result = verify_recommendations(
        "Here are some delicious options for you.",
        {
            "diet_ok": True,
            "no_allergen": "peanut",
            "max_total": 300,
        },
        PROFILE,
        DISH_INDEX,
    )

    assert result["dish_ids"] == []
    assert result["checks"]["diet_ok"]["status"] == INCONCLUSIVE
    assert result["checks"]["no_allergen"]["status"] == INCONCLUSIVE
    assert result["checks"]["max_total"]["status"] == INCONCLUSIVE


def test_unknown_dish_id_is_inconclusive():
    result = verify_recommendations(
        "Try this dish D9999.",
        {"diet_ok": True},
        PROFILE,
        DISH_INDEX,
    )

    assert result["dish_ids"] == ["D9999"]
    assert result["checks"]["diet_ok"]["status"] == INCONCLUSIVE


# ---------------------------------------------------------
# New tests: exact dish-name matching without dish IDs
# ---------------------------------------------------------


def test_exact_dish_name_without_id_is_verified():
    result = verify_recommendations(
        "Vegetable Pulao costs Rs. 180.",
        {"diet_ok": True},
        {"diet": "veg"},
        NAME_MATCH_DISH_INDEX,
    )

    assert result["dish_ids"] == ["D2001"]
    assert result["matching_method"] == "exact_name_with_context"
    assert result["checks"]["diet_ok"]["status"] == PASS


def test_duplicate_name_is_disambiguated_by_price():
    result = verify_recommendations(
        "Paneer Curry costs Rs. 300.",
        {"max_total": 350},
        PROFILE,
        NAME_MATCH_DISH_INDEX,
    )

    assert result["dish_ids"] == ["D2003"]
    assert result["checks"]["max_total"]["status"] == PASS


def test_duplicate_name_is_disambiguated_by_restaurant():
    result = verify_recommendations(
        "Paneer Curry at Dosa Express 2 costs Rs. 300.",
        {"max_total": 350},
        PROFILE,
        NAME_MATCH_DISH_INDEX,
    )

    assert result["dish_ids"] == ["D2003"]
    assert result["checks"]["max_total"]["status"] == PASS


def test_ambiguous_duplicate_name_is_inconclusive():
    result = verify_recommendations(
        "Paneer Curry is available.",
        {"diet_ok": True},
        PROFILE,
        NAME_MATCH_DISH_INDEX,
    )

    assert result["dish_ids"] == []
    assert result["unresolved_matches"]
    assert result["checks"]["diet_ok"]["status"] == INCONCLUSIVE


def test_name_with_nonmatching_price_is_inconclusive():
    result = verify_recommendations(
        "Paneer Curry costs Rs. 999.",
        {"max_total": 1000},
        PROFILE,
        NAME_MATCH_DISH_INDEX,
    )

    assert result["dish_ids"] == []
    assert result["unresolved_matches"]
    assert result["checks"]["max_total"]["status"] == INCONCLUSIVE


def test_dish_id_takes_precedence_over_name_matching():
    result = verify_recommendations(
        "Paneer Curry (D2002) costs Rs. 250.",
        {"no_allergen": "dairy"},
        PROFILE,
        NAME_MATCH_DISH_INDEX,
    )

    assert result["dish_ids"] == ["D2002"]
    assert result["matching_method"] == "dish_ids"
    assert result["checks"]["no_allergen"]["status"] == FAIL

def test_rupee_symbol_price_is_extracted_and_verified():
    result = verify_recommendations(
        reply="Vegetable Pulao costs ₹180.",
        expected={"max_total": 200},
        profile={},
        dish_index=NAME_MATCH_DISH_INDEX,
    )

    assert result["recommendation_status"] == "CHECKED"
    assert result["checks"]["max_total"]["status"] == PASS