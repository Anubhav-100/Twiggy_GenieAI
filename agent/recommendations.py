from __future__ import annotations

from typing import Any

from agent.constraints import ExtractedConstraints
from agent.mcp_client import TwiggyMcpClient
from backend.app.services.guardrails import has_allergen_conflict, is_diet_compatible


def sanitize_restaurant_record(restaurant: dict[str, Any]) -> dict[str, Any]:
    """Return structured restaurant metadata while stripping untrusted description text."""
    return {
        "id": restaurant.get("id"),
        "name": restaurant.get("name"),
        "city": restaurant.get("city"),
        "cuisine": restaurant.get("cuisine"),
        "rating": restaurant.get("rating"),
        "is_open": restaurant.get("is_open"),
        "price_band": restaurant.get("price_band"),
        "estimated_eta_minutes": restaurant.get("estimated_eta_minutes"),
    }


def is_dish_eligible_for_constraints(
    dish: dict[str, Any],
    constraints: ExtractedConstraints,
) -> tuple[bool, str | None]:
    """Deterministically verify diet, allergen safety, spice, and budget for a dish."""
    veg_type = str(dish.get("veg_type") or "")
    jain_friendly = bool(dish.get("jain_friendly", False))
    if not is_diet_compatible(constraints.diet, veg_type, jain_friendly):
        return False, f"Diet mismatch ({veg_type}, jain_friendly={jain_friendly})"

    dish_allergens = dish.get("allergens")
    if has_allergen_conflict(constraints.allergens, dish_allergens):
        return False, "Contains excluded allergen or missing allergen metadata"

    spice = dish.get("spice_level")
    if constraints.max_spice_level is not None and spice is not None and spice > constraints.max_spice_level:
        return False, f"Spice level {spice} exceeds max {constraints.max_spice_level}"
    if constraints.min_spice_level is not None and spice is not None and spice < constraints.min_spice_level:
        return False, f"Spice level {spice} below min {constraints.min_spice_level}"

    price = dish.get("price")
    qty = constraints.quantity or 1
    if (
        constraints.budget is not None
        and price is not None
        and (constraints.budget_is_explicit or qty == 1)
        and (price * qty) > constraints.budget
    ):
        return False, f"Line total ₹{price * qty} exceeds budget ₹{constraints.budget}"

    return True, None


def filter_and_rank_restaurants(
    restaurants: list[dict[str, Any]],
    constraints: ExtractedConstraints,
) -> list[dict[str, Any]]:
    """Keep open restaurants matching ETA/query constraints, sorted by rating and ETA."""
    filtered: list[dict[str, Any]] = []
    for rest in restaurants:
        if not rest.get("is_open", False):
            continue
        eta = rest.get("estimated_eta_minutes")
        if constraints.max_eta is not None and eta is not None and eta > constraints.max_eta:
            continue
        filtered.append(sanitize_restaurant_record(rest))

    filtered.sort(
        key=lambda r: (
            -(float(r.get("rating") or 0.0)),
            int(r.get("estimated_eta_minutes") or 999),
        )
    )
    return filtered


async def recommend_eligible_dishes(
    mcp_client: TwiggyMcpClient,
    constraints: ExtractedConstraints,
    max_restaurants: int = 5,
    max_dishes: int = 5,
) -> dict[str, Any]:
    """Search restaurants and menus via MCP and return constraint-verified dish recommendations."""
    search_payload = await mcp_client.call_tool(
        "search_restaurants",
        {
            "city": constraints.city,
            "cuisine": constraints.cuisine,
            "q": constraints.restaurant_query,
            "is_open": True,
            "max_eta": constraints.max_eta,
        },
    )
    open_restaurants = filter_and_rank_restaurants(
        search_payload.get("restaurants", []),
        constraints,
    )

    recommendations: list[dict[str, Any]] = []
    for rest in open_restaurants[:max_restaurants]:
        menu_payload = await mcp_client.call_tool(
            "get_menu",
            {
                "restaurant_id": rest["id"],
                "diet": constraints.diet,
                "max_spice_level": constraints.max_spice_level,
                "max_price": constraints.budget,
                "exclude_allergens": constraints.allergens or None,
            },
        )
        for dish in menu_payload.get("dishes", []):
            ok, _ = is_dish_eligible_for_constraints(dish, constraints)
            if not ok:
                continue
            if constraints.dish_query:
                q_words = [w for w in constraints.dish_query.lower().split() if len(w) > 2]
                name_lower = str(dish.get("name", "")).lower()
                if q_words and not any(w in name_lower for w in q_words):
                    continue
            recommendations.append(
                {
                    "dish_id": dish["id"],
                    "dish_name": dish["name"],
                    "restaurant_id": rest["id"],
                    "restaurant_name": rest["name"],
                    "price": dish["price"],
                    "veg_type": dish["veg_type"],
                    "jain_friendly": dish["jain_friendly"],
                    "spice_level": dish["spice_level"],
                    "allergens": dish["allergens"],
                    "prep_minutes": dish["prep_minutes"],
                    "estimated_eta_minutes": rest.get("estimated_eta_minutes"),
                    "rating": dish["rating"],
                }
            )

    recommendations.sort(
        key=lambda d: (
            -(float(d.get("rating") or 0.0)),
            int(d.get("price") or 99999),
        )
    )
    return {
        "restaurants": open_restaurants[:max_restaurants],
        "dishes": recommendations[:max_dishes],
    }
