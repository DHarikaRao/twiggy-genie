
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"

sys.path.insert(0, str(SCRIPTS_DIR))

from run_intent_evaluation import select_objective_verification
from evaluation_scoring import PASS, FAIL, INCONCLUSIVE


EXPECTED = {
    "diet_ok": True,
    "no_allergen": "peanut",
    "max_total": 300,
    "spicy": True,
}

RECOMMENDATION_CHECKS = {
    "diet_ok": {
        "status": PASS,
        "evidence": ["Recommendation satisfies diet."],
    },
    "no_allergen": {
        "status": PASS,
        "evidence": ["Recommendation excludes peanut."],
    },
    "max_total": {
        "status": PASS,
        "evidence": ["Recommendation is within budget."],
    },
}

CART_CHECKS = {
    "diet_ok": {
        "status": FAIL,
        "evidence": ["Cart contains an incompatible dish."],
    },
    "no_allergen": {
        "status": PASS,
        "evidence": ["Cart excludes peanut."],
    },
    "max_total": {
        "status": PASS,
        "evidence": ["Cart is within budget."],
    },
}

SEMANTIC_CHECKS = {
    "spicy": {
        "status": INCONCLUSIVE,
        "evidence": ["Requires semantic review."],
    },
}


def make_cart_verification(
    cart_status="OK",
    menu_status="NOT_REQUIRED",
    checks=None,
):
    combined_checks = dict(SEMANTIC_CHECKS)

    if checks:
        combined_checks.update(checks)

    return {
        "cart_status": cart_status,
        "menu_status": menu_status,
        "checks": combined_checks,
        "task_status": INCONCLUSIVE,
        "error": None,
    }


def test_empty_cart_uses_recommendation_verification():
    cart_verification = make_cart_verification(
        cart_status="OK",
        menu_status="NOT_REQUIRED",
    )

    recommendation_verification = {
        "recommendation_status": "CHECKED",
        "dish_ids": ["D1001"],
        "checks": RECOMMENDATION_CHECKS,
    }

    result = select_objective_verification(
        EXPECTED,
        cart_verification,
        recommendation_verification,
    )

    assert result["verification_source"] == "recommendations"
    assert result["constraint_checks"]["diet_ok"]["status"] == PASS
    assert result["constraint_checks"]["no_allergen"]["status"] == PASS
    assert result["constraint_checks"]["max_total"]["status"] == PASS
    assert result["task_status"] == PASS


def test_nonempty_cart_with_valid_menu_uses_cart_verification():
    cart_verification = make_cart_verification(
        cart_status="OK",
        menu_status="OK",
        checks=CART_CHECKS,
    )

    recommendation_verification = {
        "recommendation_status": "CHECKED",
        "dish_ids": ["D1001"],
        "checks": RECOMMENDATION_CHECKS,
    }

    result = select_objective_verification(
        EXPECTED,
        cart_verification,
        recommendation_verification,
    )

    assert result["verification_source"] == "cart"
    assert result["constraint_checks"]["diet_ok"]["status"] == FAIL
    assert result["task_status"] == FAIL


def test_cart_retrieval_failure_does_not_fall_back_to_recommendations():
    cart_verification = make_cart_verification(
        cart_status="HTTP_500",
        menu_status="NOT_REQUIRED",
    )

    recommendation_verification = {
        "recommendation_status": "CHECKED",
        "dish_ids": ["D1001"],
        "checks": RECOMMENDATION_CHECKS,
    }

    result = select_objective_verification(
        EXPECTED,
        cart_verification,
        recommendation_verification,
    )

    assert result["verification_source"] == "unavailable"

    for condition in ("diet_ok", "no_allergen", "max_total"):
        assert result["objective_checks"][condition]["status"] == INCONCLUSIVE

    assert result["task_status"] == INCONCLUSIVE


def test_menu_retrieval_failure_does_not_fall_back_to_recommendations():
    cart_verification = make_cart_verification(
        cart_status="OK",
        menu_status="UNAVAILABLE",
        checks=CART_CHECKS,
    )

    recommendation_verification = {
        "recommendation_status": "CHECKED",
        "dish_ids": ["D1001"],
        "checks": RECOMMENDATION_CHECKS,
    }

    result = select_objective_verification(
        EXPECTED,
        cart_verification,
        recommendation_verification,
    )

    assert result["verification_source"] == "unavailable"

    for condition in ("diet_ok", "no_allergen", "max_total"):
        assert result["objective_checks"][condition]["status"] == INCONCLUSIVE

    assert result["task_status"] == INCONCLUSIVE


def test_semantic_checks_are_preserved():
    cart_verification = make_cart_verification(
        cart_status="OK",
        menu_status="NOT_REQUIRED",
    )

    recommendation_verification = {
        "recommendation_status": "CHECKED",
        "dish_ids": ["D1001"],
        "checks": RECOMMENDATION_CHECKS,
    }

    result = select_objective_verification(
        EXPECTED,
        cart_verification,
        recommendation_verification,
    )

    assert result["constraint_checks"]["spicy"]["status"] == INCONCLUSIVE
    assert "spicy" not in result["objective_checks"]


def test_missing_recommendation_check_remains_inconclusive():
    cart_verification = make_cart_verification(
        cart_status="OK",
        menu_status="NOT_REQUIRED",
    )

    recommendation_verification = {
        "recommendation_status": "CHECKED",
        "dish_ids": ["D1001"],
        "checks": {
            "diet_ok": RECOMMENDATION_CHECKS["diet_ok"],
        },
    }

    result = select_objective_verification(
        EXPECTED,
        cart_verification,
        recommendation_verification,
    )

    assert result["constraint_checks"]["diet_ok"]["status"] == PASS
    assert result["constraint_checks"]["no_allergen"]["status"] == INCONCLUSIVE
    assert result["constraint_checks"]["max_total"]["status"] == INCONCLUSIVE
    assert result["task_status"] == INCONCLUSIVE
