from __future__ import annotations

import re
from typing import Any

from agent.constraints import ExtractedConstraints

_EXPLICIT_AFFIRMATIVES = {
    "yes",
    "y",
    "yes please",
    "yes, please",
    "yes place order",
    "yes, place order",
    "yes, place the order",
    "confirm",
    "confirm order",
    "confirmed",
    "place order",
    "place the order",
    "go ahead",
    "proceed",
    "ok place it",
    "yes confirm",
}

_NEGATIVE_REPLIES = {
    "no",
    "n",
    "nope",
    "nah",
    "cancel",
    "stop",
    "wait",
    "don't order",
    "do not order",
    "nevermind",
    "never mind",
}


def build_clarification_question(constraints: ExtractedConstraints) -> str | None:
    """Return a single concise clarifying question when the request is ambiguous."""
    if not constraints.is_ambiguous:
        return None
    if constraints.intent == "modify_cart":
        return "Your cart is currently empty — which dish would you like to order?"
    city = constraints.city or "your city"
    return (
        f"What cuisine or dish are you in the mood for in {city}, "
        "and do you have a budget in mind?"
    )


def is_explicit_confirmation(text: str) -> bool:
    """Return True only for unambiguous affirmative order-placement replies."""
    cleaned = re.sub(r"[.!]+$", "", text.strip().lower())
    return cleaned in _EXPLICIT_AFFIRMATIVES


def is_negative_confirmation(text: str) -> bool:
    """Return True when the user declines or cancels order confirmation."""
    cleaned = re.sub(r"[.!]+$", "", text.strip().lower())
    return cleaned in _NEGATIVE_REPLIES


def format_order_preview(preview: dict[str, Any]) -> str:
    """Format a complete order preview for explicit user confirmation."""
    lines: list[str] = [
        f"Order Preview from {preview.get('restaurant_name', preview.get('restaurant_id'))}:"
    ]
    for item in preview.get("items", []):
        lines.append(
            f"- {item['dish_name']} x{item['quantity']} = ₹{item['line_total']} "
            f"(₹{item['unit_price']} each)"
        )
    lines.append(f"Subtotal: ₹{preview.get('subtotal', 0)}")
    if preview.get("delivery_fee", 0):
        lines.append(f"Delivery fee: ₹{preview['delivery_fee']}")
    if preview.get("tax", 0):
        lines.append(f"Tax: ₹{preview['tax']}")
    lines.append(f"Total: ₹{preview.get('total', 0)}")
    lines.append(f"Estimated delivery ETA: {preview.get('eta_minutes', '?')} mins")

    if preview.get("requires_reconfirmation"):
        threshold = preview.get("high_value_threshold_inr", 2000)
        lines.append(
            f"High-value order notice: Total exceeds ₹{threshold}. "
            "Please reply again with explicit confirmation to proceed."
        )

    lines.append("Please reply 'yes' to confirm and place your order, or 'no' to cancel.")
    return "\n".join(lines)
