# Canonical values supported by the project.
VALID_DIETS = {"veg", "jain", "eggetarian", "nonveg"}

DIET_ALIASES = {
    "vegetarian": "veg",
    "vegetarian_only": "veg",
    "non-veg": "nonveg",
    "non veg": "nonveg",
    "non_veg": "nonveg",
    "non vegetarian": "nonveg",
    "non-vegetarian": "nonveg",
    "eggitarian": "eggetarian",
}

KNOWN_CITIES = {
    "bengaluru": "Bengaluru",
    "chennai": "Chennai",
    "delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "mumbai": "Mumbai",
    "pune": "Pune",
}

KNOWN_ALLERGENS = {
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
}


def normalize_diet(value: str) -> str:
    """Return a canonical diet preference."""
    normalized = value.strip().lower()
    normalized = DIET_ALIASES.get(normalized, normalized)

    if normalized not in VALID_DIETS:
        raise ValueError(f"Unsupported diet preference: {value}")

    return normalized


def normalize_allergens(values: list[str]) -> list[str]:
    """Normalize allergen labels without silently dropping unknown values."""
    normalized = set()

    for value in values:
        allergen = value.strip().lower()
        allergen = allergen.replace("-", "_").replace(" ", "_")

        if allergen:
            normalized.add(allergen)

    return sorted(normalized)


def normalize_city(value: str) -> str:
    """Use the dataset's canonical spelling for known cities."""
    city = value.strip()

    return KNOWN_CITIES.get(city.lower(), city)