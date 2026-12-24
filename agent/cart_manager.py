from __future__ import annotations

import re
from typing import Any

from agent.constraints import ExtractedConstraints
from agent.mcp_client import TwiggyMcpClient
from agent.recommendations import is_dish_eligible_for_constraints


def resolve_referenced_cart_item(
    user_text: str,
    cart_summary: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Resolve contextual references ('it', 'that', or dish keywords like 'paneer') to a cart item."""
    if not cart_summary:
        return None
    items: list[dict[str, Any]] = list(cart_summary.get("items") or [])
    if not items:
        return None

    text_lower = user_text.lower()
    # Direct name-word match first (e.g., "replace the paneer")
    for item in items:
        dish_name = str(item.get("dish_name", "")).lower()
        words = [w for w in re.findall(r"[a-z]+", dish_name) if len(w) > 2]
        if any(re.search(rf"\b{re.escape(w)}\b", text_lower) for w in words):
            return item

    # Pronouns ("it", "that", "one") when cart has a single item or latest item
    if re.search(r"\b(it|that|this|one)\b", text_lower) or len(items) == 1:
        return items[-1]

    return None


def interpret_cart_total(cart_summary: dict[str, Any] | None) -> str:
    """Format a deterministic, backend-authoritative cart summary and subtotal."""
    if not cart_summary or not cart_summary.get("items"):
        return "Your cart is currently empty (₹0)."

    lines: list[str] = []
    for item in cart_summary["items"]:
        lines.append(
            f"- {item['dish_name']} x{item['quantity']} = ₹{item['line_total']} "
            f"(₹{item['unit_price']} each)"
        )
    restaurant_name = cart_summary.get("restaurant_name") or cart_summary.get("restaurant_id") or "Restaurant"
    subtotal = cart_summary.get("subtotal", 0)
    return f"Cart from {restaurant_name}:\n" + "\n".join(lines) + f"\nSubtotal: ₹{subtotal}"


async def apply_quantity_change_via_mcp(
    mcp_client: TwiggyMcpClient,
    dish_id: str,
    target_quantity: int,
) -> dict[str, Any]:
    """Update a dish's quantity toward target_quantity using MCP view_cart + add_to_cart."""
    if target_quantity <= 0:
        raise ValueError("Target quantity must be positive.")

    cart = await mcp_client.call_tool("view_cart", {})
    existing = next(
        (item for item in (cart.get("items") or []) if item.get("dish_id") == dish_id),
        None,
    )
    current_qty = int(existing["quantity"]) if existing else 0
    delta = target_quantity - current_qty

    if delta <= 0:
        return cart
    return await mcp_client.call_tool("add_to_cart", {"dish_id": dish_id, "quantity": delta})


async def find_replacement_dish_via_mcp(
    mcp_client: TwiggyMcpClient,
    restaurant_id: str,
    current_item: dict[str, Any],
    constraints: ExtractedConstraints,
    candidate_dishes: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Find an eligible replacement dish from the same restaurant matching updated constraints."""
    menu_payload = await mcp_client.call_tool(
        "get_menu",
        {
            "restaurant_id": restaurant_id,
            "diet": constraints.diet,
            "max_spice_level": constraints.max_spice_level,
            "max_price": constraints.budget,
            "exclude_allergens": constraints.allergens or None,
        },
    )
    dishes = menu_payload.get("dishes", [])
    current_dish_id = current_item.get("dish_id")

    # Look up current spice level if "less spicy" was requested without an explicit cap
    current_spice: int | None = None
    for d in (candidate_dishes or []) + dishes:
        if d.get("id") == current_dish_id:
            current_spice = d.get("spice_level")
            break

    eligible: list[dict[str, Any]] = []
    for dish in dishes:
        if dish.get("id") == current_dish_id:
            continue
        ok, _ = is_dish_eligible_for_constraints(dish, constraints)
        if not ok:
            continue
        if (
            constraints.max_spice_level is not None
            and current_spice is not None
            and dish.get("spice_level") is not None
            and dish["spice_level"] >= current_spice
        ):
            continue
        eligible.append(dish)

    if not eligible:
        return None

    eligible.sort(key=lambda d: (-(float(d.get("rating") or 0.0)), int(d.get("price") or 99999)))
    return eligible[0]
