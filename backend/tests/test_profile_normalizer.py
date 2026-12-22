import pytest

from app.services.profile_normalizer import (
    normalize_diet,
    normalize_allergens,
    normalize_city,
)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("veg", "veg"),
        ("vegetarian", "veg"),
        ("non-veg", "nonveg"),
        ("eggitarian", "eggetarian"),
        ("jain", "jain"),
    ]
)
def test_normalize_diet(value, expected):
    assert normalize_diet(value) == expected


def test_invalid_diet():
    with pytest.raises(ValueError):
        normalize_diet("anything")


def test_normalize_allergens():
    result = normalize_allergens(
        ["Peanut", "dairy", "PEANUT", "tree nut"]
    )

    assert result == ["dairy", "peanut", "tree_nut"]


def test_unknown_allergen_is_preserved():
    result = normalize_allergens(["unknown allergen"])

    assert result == ["unknown_allergen"]


def test_normalize_city():
    assert normalize_city("hyderabad") == "Hyderabad"
    assert normalize_city("BENGALURU") == "Bengaluru"