from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from backend.app.services.guardrails import normalize_allergens

KNOWN_CITIES: tuple[str, ...] = (
    "Bengaluru",
    "Bangalore",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Pune",
    "Chennai",
)

CITY_ALIASES: dict[str, str] = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "mumbai": "Mumbai",
    "delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "pune": "Pune",
    "chennai": "Chennai",
}

KNOWN_CUISINES: tuple[str, ...] = (
    "South Indian",
    "North Indian",
    "Chinese",
    "Biryani",
    "Mughlai",
    "Italian",
    "Pizza",
    "Street Food",
    "Fast Food",
    "Desserts",
    "Bakery",
    "Cafe",
    "Healthy",
    "Seafood",
    "Tandoor",
)

WORD_NUMBERS: dict[str, int] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}

DIET_STRICTNESS: dict[str, int] = {
    "jain": 4,
    "veg": 3,
    "eggetarian": 2,
    "nonveg": 1,
}

ALLERGEN_KEYWORDS: tuple[str, ...] = (
    "peanut",
    "peanuts",
    "tree_nut",
    "tree_nuts",
    "nuts",
    "nut",
    "dairy",
    "milk",
    "lactose",
    "gluten",
    "wheat",
    "soy",
    "soya",
    "soybean",
    "egg",
    "eggs",
    "sesame",
    "shellfish",
    "fish",
    "mustard",
)


class ExtractedConstraints(BaseModel):
    """Structured user intent and ordering constraints."""

    intent: Literal[
        "order",
        "browse",
        "modify_cart",
        "preview",
        "confirm_order",
        "cancel_confirm",
        "track_order",
        "cancel_order",
    ] = "order"
    city: str | None = None
    cuisine: str | None = None
    restaurant_query: str | None = None
    dish_query: str | None = None
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    budget: int | None = None
    budget_is_explicit: bool = False
    max_eta: int | None = None
    min_spice_level: int | None = None
    max_spice_level: int | None = None
    quantity: int | None = None
    is_ambiguous: bool = False


def _detect_intent(text_lower: str) -> str:
    stripped = text_lower.strip()
    if any(p in stripped for p in ("track my order", "track order", "where is my order", "order status")):
        return "track_order"
    if any(p in stripped for p in ("cancel order", "cancel my order")):
        return "cancel_order"
    if stripped in {"yes", "y", "yes please", "confirm", "confirm order", "place order", "go ahead", "ok place it"}:
        return "confirm_order"
    if stripped in {"no", "nope", "cancel", "don't order", "do not order", "stop"}:
        return "cancel_confirm"
    if any(p in stripped for p in ("preview", "show cart", "view cart", "what's in my cart", "whats in my cart", "what's the total", "whats the total")):
        return "preview"
    if any(p in stripped for p in ("make it", "swap", "replace", "remove", "change quantity", "add another")):
        return "modify_cart"
    if any(p in stripped for p in ("browse", "show restaurants", "list restaurants", "what restaurants")):
        return "browse"
    return "order"


def _extract_quantity(text_lower: str) -> int | None:
    if m := re.search(r"\bmake it\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b", text_lower):
        raw = m.group(1)
        return int(raw) if raw.isdigit() else WORD_NUMBERS[raw]
    if m := re.search(r"\bfor\s+(two|three|four|five|six|\d+)\b", text_lower):
        raw = m.group(1)
        return int(raw) if raw.isdigit() else WORD_NUMBERS[raw]
    if m := re.search(
        r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?!minutes?\b|mins?\b|rupees?\b|rs\b|inr\b)[a-z]+",
        text_lower,
    ):
        raw = m.group(1)
        val = int(raw) if raw.isdigit() else WORD_NUMBERS.get(raw)
        if val and 1 <= val <= 50:
            return val
    return None


def _strictest_diet(profile_diet: str | None, requested_diet: str | None) -> Literal["veg", "jain", "eggetarian", "nonveg"]:
    base = (profile_diet or "veg").strip().lower()
    if base not in DIET_STRICTNESS:
        base = "veg"
    if requested_diet and requested_diet in DIET_STRICTNESS:
        if DIET_STRICTNESS[requested_diet] >= DIET_STRICTNESS[base]:
            return requested_diet  # type: ignore[return-value]
    return base  # type: ignore[return-value]


def extract_constraints(
    text: str,
    profile: dict[str, Any] | None = None,
    prior: dict[str, Any] | None = None,
    has_active_cart: bool = False,
) -> ExtractedConstraints:
    """Deterministically extract ordering constraints, merged safely with verified profile."""
    text_lower = text.lower().strip()
    prof = profile or {}
    prev = prior or {}

    intent = _detect_intent(text_lower)

    # City: explicit in message -> prior -> verified profile
    city = prev.get("city") or prof.get("city")
    for alias, canonical in CITY_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", text_lower):
            city = canonical
            break

    # Cuisine
    cuisine = prev.get("cuisine")
    for known in KNOWN_CUISINES:
        if known.lower() in text_lower:
            cuisine = known
            break

    # Restaurant preference (e.g. "from Spice House 7", "from Meghana's")
    restaurant_query = prev.get("restaurant_query")
    if m := re.search(r"\bfrom\s+([a-z0-9 '&.-]{2,40}?)(?:,|\.|!|\bfor\b|\bunder\b|\bwith\b|\bwhatever\b|$)", text_lower):
        candidate = m.group(1).strip()
        if candidate and candidate not in CITY_ALIASES:
            restaurant_query = candidate

    # Diet: cannot loosen verified profile diet
    requested_diet: str | None = None
    if re.search(r"\bjain\b", text_lower):
        requested_diet = "jain"
    elif re.search(r"\b(vegetarian|veg)\b", text_lower) and "non-veg" not in text_lower and "nonveg" not in text_lower:
        requested_diet = "veg"
    elif re.search(r"\beggetarian\b", text_lower):
        requested_diet = "eggetarian"
    elif re.search(r"\b(non-veg|nonveg|non vegetarian)\b", text_lower):
        requested_diet = "nonveg"
    diet = _strictest_diet(prof.get("diet"), requested_diet)

    # Allergens: union of verified profile allergens and newly requested exclusions
    extracted_allergens: list[str] = list(prof.get("allergens") or [])
    for kw in ALLERGEN_KEYWORDS:
        if re.search(rf"\b(?:no|without|exclude|allergic to|allergy to|free of)\s+{re.escape(kw)}\b", text_lower):
            extracted_allergens.append(kw)
    allergens = normalize_allergens(extracted_allergens)

    # Budget
    profile_budget = (
        prof.get("default_budget")
        if prof.get("default_budget") is not None
        else prof.get("budget")
    )
    budget = prev.get("budget") if prev.get("budget") is not None else profile_budget
    budget_is_explicit = bool(prev.get("budget_is_explicit", False))
    if m := re.search(r"(?:under|below|within|max|budget(?:\s+of)?)\s*(?:₹|rs\.?|inr)?\s*(\d{2,5})\b", text_lower):
        budget = int(m.group(1))
        budget_is_explicit = True
    elif m := re.search(r"(?:₹|rs\.?)\s*(\d{2,5})\b", text_lower):
        budget = int(m.group(1))
        budget_is_explicit = True

    # Delivery ETA
    max_eta = prev.get("max_eta")
    if m := re.search(r"(?:in|within|under|arrives in)\s*(\d{1,3})\s*(?:minutes?|mins?)\b", text_lower):
        max_eta = int(m.group(1))

    # Spice level
    min_spice = prev.get("min_spice_level")
    max_spice = prev.get("max_spice_level")
    if any(p in text_lower for p in ("less spicy", "mild", "not spicy", "low spice", "light")):
        max_spice = 2
        min_spice = None
    elif "extra spicy" in text_lower or "very spicy" in text_lower:
        min_spice = 4
        max_spice = None
    elif re.search(r"\bspicy\b", text_lower):
        min_spice = 3
        max_spice = None

    # Quantity
    quantity = _extract_quantity(text_lower)
    if quantity is None and intent == "order":
        quantity = prev.get("quantity")

    # Dish query hint for vague/specific dish checks
    dish_query = prev.get("dish_query")
    if m := re.search(
        r"\b(?:want|order|get me|craving|for)\s+(?:\d+\s+)?([a-z\s]{3,35}?)(?:\s+under|\s+in\s+\d|\s+from|\s+without|\s+no\s+|\s+for\s+|$)",
        text_lower,
    ):
        cand = m.group(1).strip()
        if cand and cand not in {"something", "something nice", "food", "lunch", "dinner", "a", "an"}:
            dish_query = cand

    # Ambiguity check: underspecified open-ended request or cart modification with no active cart
    vague_phrases = ("something nice", "anything", "surprise me", "hungry", "food please", "what should i eat")
    has_specific_signal = any([cuisine, restaurant_query, dish_query, min_spice is not None, max_spice is not None, budget_is_explicit])
    missing_cart_reference = intent == "modify_cart" and not has_active_cart and not prev
    is_ambiguous = missing_cart_reference or (
        intent == "order"
        and (any(v in text_lower for v in vague_phrases) or not has_specific_signal)
        and not restaurant_query
        and not dish_query
        and not cuisine
    )

    return ExtractedConstraints(
        intent=intent,  # type: ignore[arg-type]
        city=city,
        cuisine=cuisine,
        restaurant_query=restaurant_query,
        dish_query=dish_query,
        diet=diet,
        allergens=allergens,
        budget=budget,
        budget_is_explicit=budget_is_explicit,
        max_eta=max_eta,
        min_spice_level=min_spice,
        max_spice_level=max_spice,
        quantity=quantity,
        is_ambiguous=is_ambiguous,
    )
