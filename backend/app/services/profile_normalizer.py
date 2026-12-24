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

# These labels match the original AccioJob dataset.
VALID_ALLERGENS = {
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
}

# Map common names and synonyms to the dataset's canonical labels.
ALLERGEN_ALIASES = {
    # Peanut
    "peanuts": ["peanut"],
    "groundnut": ["peanut"],
    "groundnuts": ["peanut"],
    "ground_nut": ["peanut"],
    "ground_nuts": ["peanut"],

    # Tree nuts
    "nut": ["peanut", "tree_nut"],
    "nuts": ["peanut", "tree_nut"],
    "treenut": ["tree_nut"],
    "tree_nuts": ["tree_nut"],
    "cashew": ["tree_nut"],
    "cashews": ["tree_nut"],
    "almond": ["tree_nut"],
    "almonds": ["tree_nut"],
    "walnut": ["tree_nut"],
    "walnuts": ["tree_nut"],
    "pistachio": ["tree_nut"],
    "pistachios": ["tree_nut"],
    "hazelnut": ["tree_nut"],
    "hazelnuts": ["tree_nut"],
    "pecan": ["tree_nut"],
    "pecans": ["tree_nut"],
    "macadamia": ["tree_nut"],
    "brazil_nut": ["tree_nut"],

    # Dairy
    "milk": ["dairy"],
    "lactose": ["dairy"],
    "paneer": ["dairy"],
    "cheese": ["dairy"],
    "butter": ["dairy"],
    "cream": ["dairy"],
    "curd": ["dairy"],
    "yogurt": ["dairy"],
    "yoghurt": ["dairy"],
    "whey": ["dairy"],

    # Egg
    "eggs": ["egg"],

    # Gluten
    "wheat": ["gluten"],
    "barley": ["gluten"],
    "rye": ["gluten"],

    # Soy
    "soya": ["soy"],
    "soybean": ["soy"],
    "soybeans": ["soy"],

    # Shellfish
    "prawn": ["shellfish"],
    "prawns": ["shellfish"],
    "shrimp": ["shellfish"],
    "shrimps": ["shellfish"],
    "crab": ["shellfish"],
    "lobster": ["shellfish"],
    "mussel": ["shellfish"],
    "mussels": ["shellfish"],
    "oyster": ["shellfish"],
    "oysters": ["shellfish"],
}


def normalize_diet(value: str) -> str:
    """Return a canonical diet preference."""
    if not isinstance(value, str):
        raise ValueError("Diet preference must be a string")

    normalized = value.strip().lower()
    normalized = DIET_ALIASES.get(normalized, normalized)

    if normalized not in VALID_DIETS:
        raise ValueError(f"Unsupported diet preference: {value}")

    return normalized


def normalize_allergens(values: list[str]) -> list[str]:
    """
    Normalize allergen names to the canonical labels used by the dataset.

    Unknown allergen names are rejected instead of being silently accepted.
    This prevents an unsupported user-entered name from bypassing
    the dish allergen comparison.
    """
    if not isinstance(values, list):
        raise ValueError("Allergens must be provided as a list")

    normalized = set()

    for value in values:
        if not isinstance(value, str):
            raise ValueError("Every allergen must be a string")

        key = value.strip().lower()
        key = key.replace("-", "_").replace(" ", "_")

        if not key:
            raise ValueError("Allergen names cannot be empty")

        if key in VALID_ALLERGENS:
            normalized.add(key)
            continue

        aliases = ALLERGEN_ALIASES.get(key)

        if aliases is None:
            raise ValueError(f"Unsupported allergen: {value}")

        normalized.update(aliases)

    return sorted(normalized)


def normalize_city(value: str) -> str:
    """Return the canonical name of a supported city."""
    if not isinstance(value, str):
        raise ValueError("City must be a string")

    city = value.strip().lower()

    if city not in KNOWN_CITIES:
        raise ValueError(f"Unsupported city: {value}")

    return KNOWN_CITIES[city]
