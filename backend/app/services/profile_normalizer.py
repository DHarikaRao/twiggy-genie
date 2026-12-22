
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

# Supported cities and their canonical names.
KNOWN_CITIES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "chennai": "Chennai",
    "madras": "Chennai",
    "delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "pune": "Pune",
}

# Map common allergen synonyms to dataset labels.
ALLERGEN_ALIASES = {
    "peanuts": ["peanut"],
    "groundnut": ["peanut"],
    "groundnuts": ["peanut"],
    "nut": ["peanut", "tree_nut"],
    "nuts": ["peanut", "tree_nut"],
    "treenut": ["tree_nut"],
    "tree_nuts": ["tree_nut"],
    "milk": ["dairy"],
    "lactose": ["dairy"],
    "eggs": ["egg"],
    "wheat": ["gluten"],
    "soya": ["soy"],
    "prawn": ["shellfish"],
    "prawns": ["shellfish"],
    "shrimp": ["shellfish"],
    "crab": ["shellfish"],
}


def normalize_diet(value: str) -> str:
    """Return a canonical diet preference."""
    normalized = value.strip().lower()
    normalized = DIET_ALIASES.get(normalized, normalized)

    if normalized not in VALID_DIETS:
        raise ValueError(f"Unsupported diet preference: {value}")

    return normalized


def normalize_allergens(values: list[str]) -> list[str]:
    """Normalize allergen names and map synonyms to canonical labels."""
    normalized = set()

    for value in values:
        key = value.strip().lower()
        key = key.replace("-", "_").replace(" ", "_")

        if key:
            normalized.update(ALLERGEN_ALIASES.get(key, [key]))

    return sorted(normalized)


def normalize_city(value: str) -> str:
    """Return the canonical name of a supported city."""
    city = value.strip().lower()

    if city not in KNOWN_CITIES:
        raise ValueError(f"Unsupported city: {value}")

    return KNOWN_CITIES[city]
