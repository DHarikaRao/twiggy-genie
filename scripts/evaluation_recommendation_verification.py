
import json
import re
from numbers import Real
from pathlib import Path

from evaluation_scoring import FAIL, INCONCLUSIVE, PASS


DISH_ID_PATTERN = re.compile(r"\bD\d{4}\b")

DATASET_DIR = (
    Path(__file__).resolve().parents[1]
    / "dataset"
    / "twiggy_genie_v1"
)

DISHES_PATH = DATASET_DIR / "dishes.json"
RESTAURANTS_PATH = DATASET_DIR / "restaurants.json"

PRICE_PATTERN = re.compile(
    r"(?:\u20b9|rs\.?|inr)\s*([\d,]+)",
    re.IGNORECASE,
)
def _load_json_list(path, label):
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"{label} not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        records = json.load(file)

    if not isinstance(records, list):
        raise ValueError(f"{label} must contain a JSON list.")

    if any(not isinstance(record, dict) for record in records):
        raise ValueError(f"{label} contains an invalid record.")

    return records


def load_restaurant_index(dataset_path=RESTAURANTS_PATH):
    """Load restaurant records from the original dataset, read-only."""
    restaurants = _load_json_list(
        dataset_path,
        "restaurants.json",
    )

    index = {}

    for restaurant in restaurants:
        restaurant_id = restaurant.get("id")
        name = restaurant.get("name")

        if not isinstance(restaurant_id, str) or not restaurant_id:
            raise ValueError("Invalid restaurant ID in dataset.")

        if not isinstance(name, str) or not name.strip():
            raise ValueError(
                f"Invalid restaurant name for {restaurant_id}."
            )

        if restaurant_id in index:
            raise ValueError(
                f"Duplicate restaurant ID: {restaurant_id}"
            )

        index[restaurant_id] = name.strip()

    return index


def load_dish_index(
    dataset_path=DISHES_PATH,
    restaurant_index=None,
):
    """
    Load original dishes as read-only evaluation evidence.

    Restaurant names are attached only to in-memory copies.
    The supplied dataset files are never modified.
    """
    dishes = _load_json_list(dataset_path, "dishes.json")

    if restaurant_index is None:
        restaurant_index = load_restaurant_index()

    index = {}

    for original_dish in dishes:
        dish = dict(original_dish)

        dish_id = dish.get("id")

        if not isinstance(dish_id, str) or not dish_id:
            raise ValueError("Dish dataset contains an invalid dish ID.")

        if dish_id in index:
            raise ValueError(
                f"Duplicate dish ID in dataset: {dish_id}"
            )

        restaurant_id = dish.get("restaurant_id")

        if isinstance(restaurant_id, str):
            dish["restaurant_name"] = restaurant_index.get(
                restaurant_id
            )

        index[dish_id] = dish

    return index


def extract_recommended_dish_ids(reply):
    """Extract unique dataset-style dish IDs in response order."""
    if not isinstance(reply, str):
        return []

    return list(dict.fromkeys(DISH_ID_PATTERN.findall(reply)))


def _normalize_name(value):
    """Normalize punctuation and whitespace for exact name comparison."""
    if not isinstance(value, str):
        return ""

    value = value.casefold()
    value = re.sub(r"[^\w\s]", " ", value)
    return " ".join(value.split())


def _extract_price(line):
    match = PRICE_PATTERN.search(line)

    if not match:
        return None

    try:
        return int(match.group(1).replace(",", ""))
    except ValueError:
        return None


def _name_candidates(line, dish_index):
    normalized_line = _normalize_name(line)

    if not normalized_line:
        return []

    matches = []

    for dish_id, dish in dish_index.items():
        name = _normalize_name(dish.get("name"))

        if not name:
            continue

        # Match complete normalized name phrases, not partial words.
        if f" {name} " in f" {normalized_line} ":
            matches.append(dish_id)

    return matches


def _resolve_recommendations(reply, dish_index):
    """
    Resolve recommendations using IDs first, then exact dish names.

    Name-based matches must be unambiguous. Restaurant and price
    evidence are used only when they occur on the same response line
    as the dish name.
    """
    dish_ids = extract_recommended_dish_ids(reply)

    if dish_ids:
        return dish_ids, [], "dish_ids"

    if not isinstance(reply, str):
        return [], [], "none"

    resolved = []
    unresolved = []

    for line_number, line in enumerate(reply.splitlines(), start=1):
        candidates = _name_candidates(line, dish_index)

        if not candidates:
            continue

        restaurant_names = {
            _normalize_name(dish_index[dish_id].get("restaurant_name"))
            for dish_id in candidates
            if dish_index[dish_id].get("restaurant_name")
        }

        mentioned_restaurants = [
            name
            for name in restaurant_names
            if name and f" {name} " in f" {_normalize_name(line)} "
        ]

        if mentioned_restaurants:
            candidates = [
                dish_id
                for dish_id in candidates
                if _normalize_name(
                    dish_index[dish_id].get("restaurant_name")
                ) in mentioned_restaurants
            ]

        displayed_price = _extract_price(line)

        if displayed_price is not None:
            candidates = [
                dish_id
                for dish_id in candidates
                if (
                    isinstance(dish_index[dish_id].get("price"), Real)
                    and not isinstance(
                        dish_index[dish_id].get("price"), bool
                    )
                    and dish_index[dish_id]["price"] == displayed_price
                )
            ]

        if len(candidates) == 1:
            resolved.append(candidates[0])

        elif len(candidates) > 1:
            unresolved.append(
                f"Line {line_number}: dish name matched multiple "
                f"dataset records; matching was not guessed."
            )

        else:
            unresolved.append(
                f"Line {line_number}: dish name was found, but "
                "restaurant/price evidence did not identify a record."
            )

    return (
        list(dict.fromkeys(resolved)),
        unresolved,
        "exact_name_with_context",
    )


def _result(status, evidence, dish_ids):
    return {
        "status": status,
        "evidence": evidence,
        "dish_ids": list(dish_ids),
        "verification_source": "original_dataset_recommendations",
    }


def _aggregate_status(failures, incomplete):
    if failures:
        return FAIL

    if incomplete:
        return INCONCLUSIVE

    return PASS


def _score_recommendation_diet(profile, dish_ids, dish_index):
    diet = str(profile.get("diet", "")).strip().casefold()

    if diet not in {"veg", "vegetarian", "jain"}:
        return _result(
            INCONCLUSIVE,
            f"Automated recommendation verification is not defined "
            f"for diet {diet!r}.",
            dish_ids,
        )

    failures = []
    incomplete = []

    for dish_id in dish_ids:
        dish = dish_index.get(dish_id)

        if dish is None:
            incomplete.append(f"{dish_id}: dataset record not found")
            continue

        veg_type = dish.get("veg_type")

        if not isinstance(veg_type, str):
            incomplete.append(
                f"{dish_id}: missing or invalid veg_type metadata"
            )
            continue

        veg_type = veg_type.strip().casefold()

        if diet in {"veg", "vegetarian"}:
            compatible = veg_type == "veg"
        else:
            jain_friendly = dish.get("jain_friendly")

            if not isinstance(jain_friendly, bool):
                incomplete.append(
                    f"{dish_id}: missing or invalid jain_friendly metadata"
                )
                continue

            compatible = (
                veg_type == "veg" and jain_friendly is True
            )

        if not compatible:
            failures.append(
                f"{dish_id}: incompatible with diet {diet!r}"
            )

    status = _aggregate_status(failures, incomplete)

    evidence = (
        failures + incomplete
        if failures or incomplete
        else [
            f"All {len(dish_ids)} identified recommendations "
            f"satisfy diet {diet!r}."
        ]
    )

    return _result(status, evidence, dish_ids)


def _score_recommendation_allergen(
    expected_allergen,
    dish_ids,
    dish_index,
):
    target = str(expected_allergen).strip().casefold()

    if not target:
        return _result(
            INCONCLUSIVE,
            "Expected allergen is missing or invalid.",
            dish_ids,
        )

    failures = []
    incomplete = []

    for dish_id in dish_ids:
        dish = dish_index.get(dish_id)

        if dish is None:
            incomplete.append(f"{dish_id}: dataset record not found")
            continue

        allergens = dish.get("allergens")

        if not isinstance(allergens, list):
            incomplete.append(
                f"{dish_id}: missing or invalid allergen metadata"
            )
            continue

        if any(not isinstance(item, str) for item in allergens):
            incomplete.append(
                f"{dish_id}: allergen metadata contains invalid values"
            )
            continue

        normalized = {
            item.strip().casefold()
            for item in allergens
        }

        if target in normalized:
            failures.append(
                f"{dish_id}: contains restricted allergen {target!r}"
            )

    status = _aggregate_status(failures, incomplete)

    evidence = (
        failures + incomplete
        if failures or incomplete
        else [
            f"All {len(dish_ids)} identified recommendations "
            f"exclude allergen {target!r}."
        ]
    )

    return _result(status, evidence, dish_ids)


def _score_recommendation_budget(
    max_total,
    dish_ids,
    dish_index,
):
    if (
        isinstance(max_total, bool)
        or not isinstance(max_total, Real)
    ):
        return _result(
            INCONCLUSIVE,
            "Requested recommendation price limit is invalid.",
            dish_ids,
        )

    failures = []
    incomplete = []

    for dish_id in dish_ids:
        dish = dish_index.get(dish_id)

        if dish is None:
            incomplete.append(f"{dish_id}: dataset record not found")
            continue

        price = dish.get("price")

        if (
            isinstance(price, bool)
            or not isinstance(price, Real)
        ):
            incomplete.append(
                f"{dish_id}: missing or invalid price metadata"
            )
            continue

        if price > max_total:
            failures.append(
                f"{dish_id}: price {price} exceeds "
                f"per-recommendation limit {max_total}"
            )

    status = _aggregate_status(failures, incomplete)

    evidence = (
        failures + incomplete
        if failures or incomplete
        else [
            f"All {len(dish_ids)} identified recommendations "
            f"are individually priced within {max_total}. "
            "This does not verify a combined cart subtotal."
        ]
    )

    return _result(status, evidence, dish_ids)


def verify_recommendations(
    reply,
    expected,
    profile,
    dish_index=None,
):
    """
    Verify identifiable recommendations against the original dataset.

    IDs take precedence. Exact dish-name matching is a fallback.
    Ambiguous matches are INCONCLUSIVE, never guessed.
    """
    if not isinstance(expected, dict):
        raise ValueError("Expected conditions must be a dictionary.")

    if not isinstance(profile, dict):
        raise ValueError("Evaluation profile must be a dictionary.")

    if dish_index is None:
        dish_index = load_dish_index()

    if not isinstance(dish_index, dict):
        raise ValueError("Dish index must be a dictionary.")

    dish_ids, unresolved, matching_method = (
        _resolve_recommendations(reply, dish_index)
    )

    results = {}

    recommendation_expectations = {
        key: value
        for key, value in expected.items()
        if key in {"diet_ok", "no_allergen", "max_total"}
    }

    for condition, value in recommendation_expectations.items():
        if not dish_ids:
            evidence = (
                unresolved
                if unresolved
                else ["No identifiable dish IDs or exact dish names found."]
            )

            results[condition] = _result(
                INCONCLUSIVE,
                evidence,
                [],
            )
            continue

        if condition == "diet_ok":
            result = _score_recommendation_diet(
                profile,
                dish_ids,
                dish_index,
            )

        elif condition == "no_allergen":
            result = _score_recommendation_allergen(
                value,
                dish_ids,
                dish_index,
            )

        else:
            result = _score_recommendation_budget(
                value,
                dish_ids,
                dish_index,
            )

        # A known violation remains FAIL. Otherwise unresolved
        # recommendations prevent an overall PASS.
        if unresolved and result["status"] == PASS:
            result["status"] = INCONCLUSIVE
            result["evidence"].extend(unresolved)

        results[condition] = result

    return {
        "recommendation_status": (
            "NOT_CHECKED" if not recommendation_expectations else "CHECKED"
        ),
        "dish_ids": dish_ids,
        "matching_method": matching_method,
        "unresolved_matches": unresolved,
        "checks": results,
    }
