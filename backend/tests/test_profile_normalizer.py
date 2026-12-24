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
    ],
)
def test_normalize_diet(value, expected):
    assert normalize_diet(value) == expected


def test_invalid_diet():
    with pytest.raises(ValueError):
        normalize_diet("anything")


@pytest.mark.parametrize(
    "value, expected",
    [
        ("peanuts", ["peanut"]),
        ("groundnuts", ["peanut"]),
        ("nuts", ["peanut", "tree_nut"]),
        ("cashew", ["tree_nut"]),
        ("cashews", ["tree_nut"]),
        ("almond", ["tree_nut"]),
        ("almonds", ["tree_nut"]),
        ("walnuts", ["tree_nut"]),
        ("pistachios", ["tree_nut"]),
        ("milk", ["dairy"]),
        ("paneer", ["dairy"]),
        ("cheese", ["dairy"]),
        ("butter", ["dairy"]),
        ("cream", ["dairy"]),
        ("eggs", ["egg"]),
        ("wheat", ["gluten"]),
        ("soya", ["soy"]),
        ("prawns", ["shellfish"]),
        ("shrimp", ["shellfish"]),
        ("crab", ["shellfish"]),
    ],
)
def test_allergen_synonyms(value, expected):
    assert normalize_allergens([value]) == expected


def test_normalize_allergens():
    result = normalize_allergens(
        ["Peanut", "dairy", "PEANUT", "tree nut"]
    )

    assert result == ["dairy", "peanut", "tree_nut"]


def test_allergen_synonyms_are_deduplicated():
    assert normalize_allergens(
        ["cashew", "almond", "walnut", "tree_nut"]
    ) == ["tree_nut"]


def test_allergen_names_are_case_and_space_insensitive():
    assert normalize_allergens(
        ["  CASHEW  ", "Tree Nut", "PANEER"]
    ) == ["dairy", "tree_nut"]


def test_unknown_allergen_is_rejected():
    with pytest.raises(ValueError, match="Unsupported allergen"):
        normalize_allergens(["unknown allergen"])


def test_non_string_allergen_is_rejected():
    with pytest.raises(ValueError):
        normalize_allergens(["peanut", 123])


def test_non_list_allergens_are_rejected():
    with pytest.raises(ValueError):
        normalize_allergens("peanut")


def test_empty_allergen_name_is_rejected():
    with pytest.raises(ValueError):
        normalize_allergens(["  "])


def test_normalize_city():
    assert normalize_city("hyderabad") == "Hyderabad"
    assert normalize_city("BENGALURU") == "Bengaluru"
    assert normalize_city("bangalore") == "Bengaluru"
    assert normalize_city("bombay") == "Mumbai"
    assert normalize_city("madras") == "Chennai"


def test_invalid_city():
    with pytest.raises(ValueError):
        normalize_city("Atlantis")
