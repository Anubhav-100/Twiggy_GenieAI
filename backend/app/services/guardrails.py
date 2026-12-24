from __future__ import annotations

from collections.abc import Iterable, Sequence

from backend.app.models.dish import Dish
from backend.app.models.restaurant import Restaurant
from backend.app.models.user import UserProfile

_ALLERGEN_ALIASES: dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nut": "tree_nut",
    "nuts": "tree_nut",
    "milk": "dairy",
    "dairy": "dairy",
    "lactose": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "egg": "egg",
    "eggs": "egg",
    "sesame": "sesame",
    "shellfish": "shellfish",
    "fish": "fish",
    "mustard": "mustard",
}


def normalize_allergen(label: str) -> str:
    """Normalize an allergen label into a canonical lowercase token."""
    cleaned = label.strip().lower().replace("-", "_").replace(" ", "_")
    return _ALLERGEN_ALIASES.get(cleaned, cleaned)


def normalize_allergens(labels: Iterable[str]) -> list[str]:
    """Normalize and deduplicate a collection of allergen labels while preserving order."""
    seen: set[str] = set()
    result: list[str] = []
    for raw in labels:
        token = normalize_allergen(raw)
        if token and token not in seen:
            seen.add(token)
            result.append(token)
    return result


def is_diet_compatible(diet: str, veg_type: str, jain_friendly: bool) -> bool:
    """Enforce approved diet-to-dish compatibility rules."""
    normalized_diet = diet.strip().lower()
    normalized_veg = veg_type.strip().lower()

    if normalized_diet == "veg":
        return normalized_veg == "veg"
    if normalized_diet == "jain":
        return normalized_veg == "veg" and bool(jain_friendly)
    if normalized_diet == "eggetarian":
        return normalized_veg in {"veg", "egg"}
    if normalized_diet == "nonveg":
        return normalized_veg in {"veg", "egg", "nonveg"}
    return False


def has_allergen_conflict(
    user_allergens: Sequence[str] | None,
    dish_allergens: Sequence[str] | None,
) -> bool:
    """Return True if a dish conflicts with user allergens or has missing allergen metadata."""
    if dish_allergens is None:
        return True
    if not user_allergens:
        return False

    user_set = set(normalize_allergens(user_allergens))
    dish_set = set(normalize_allergens(dish_allergens))
    return bool(user_set & dish_set)


def check_dish_eligibility(
    profile: UserProfile | None,
    dish: Dish,
    restaurant: Restaurant | None = None,
) -> tuple[bool, str | None]:
    """Validate restaurant open state, diet compatibility, and allergen safety for a dish."""
    if restaurant is not None and not restaurant.is_open:
        return False, f"Restaurant {restaurant.name} ({restaurant.id}) is currently closed."

    if dish.allergens is None:
        return False, f"Dish {dish.name} ({dish.id}) has missing allergen metadata."

    if profile is None:
        return True, None

    if not is_diet_compatible(profile.diet, dish.veg_type, dish.jain_friendly):
        return (
            False,
            f"Dish {dish.name} ({dish.veg_type}, jain_friendly={dish.jain_friendly}) "
            f"is incompatible with {profile.diet} diet.",
        )

    if has_allergen_conflict(profile.allergens, dish.allergens):
        return (
            False,
            f"Dish {dish.name} contains allergens conflicting with user profile.",
        )

    return True, None
