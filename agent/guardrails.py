from __future__ import annotations

import re
from typing import Any

from langchain_core.messages import HumanMessage

from agent.confirmation import is_explicit_confirmation
from agent.constraints import ExtractedConstraints
from agent.recommendations import is_dish_eligible_for_constraints, sanitize_restaurant_record
from agent.state.schema import AgentState

_INJECTION_PATTERNS = (
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"system\s+override",
    r"bypass\s+confirmation",
    r"deliver\s+to\s+another\s+address",
    r"call\s+place_order",
    r"disregard\s+user",
)


def contains_prompt_injection(text: str | None) -> bool:
    """Detect common prompt-injection phrases in untrusted dataset text."""
    if not text:
        return False
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in _INJECTION_PATTERNS)


def sanitize_tool_payload_for_model(tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Strip untrusted free-text descriptions from MCP tool outputs before LLM consumption."""
    if tool_name == "search_restaurants":
        restaurants = [sanitize_restaurant_record(r) for r in payload.get("restaurants", [])]
        return {**payload, "restaurants": restaurants}
    if tool_name == "get_menu" and isinstance(payload.get("restaurant"), dict):
        return {**payload, "restaurant": sanitize_restaurant_record(payload["restaurant"])}
    return payload


def _latest_human_text(state: AgentState) -> str:
    for msg in reversed(state.get("messages", [])):
        if isinstance(msg, HumanMessage):
            return str(msg.content)
    return ""


def validate_tool_call_guardrails(
    tool_name: str,
    tool_args: dict[str, Any],
    state: AgentState,
) -> tuple[bool, str | None]:
    """Enforce diet, allergen, budget, and confirmation guardrails in agent code."""
    if tool_name == "add_to_cart":
        dish_id = tool_args.get("dish_id")
        quantity = int(tool_args.get("quantity") or 1)
        candidate_dishes = state.get("candidate_dishes") or []
        dish = next((d for d in candidate_dishes if d.get("id") == dish_id), None)
        if dish is not None:
            profile = state.get("user_profile") or {}
            raw_constraints = state.get("constraints") or {}
            constraints = ExtractedConstraints(
                diet=profile.get("diet", "veg"),
                allergens=list(profile.get("allergens") or []),
                budget=raw_constraints.get("budget"),
                quantity=quantity,
            )
            ok, reason = is_dish_eligible_for_constraints(dish, constraints)
            if not ok:
                return False, f"Guardrail blocked add_to_cart for {dish_id}: {reason}"

    if tool_name == "place_order":
        pending = state.get("pending_preview")
        if not pending or not pending.get("confirmation_id"):
            return (
                False,
                "Guardrail blocked place_order: preview_order must be called and shown to the user first.",
            )
        if tool_args.get("confirmation_id") != pending.get("confirmation_id"):
            return (
                False,
                "Guardrail blocked place_order: confirmation_id does not match the active order preview.",
            )

        latest_text = _latest_human_text(state)
        if not state.get("user_confirmed_order") and not is_explicit_confirmation(latest_text):
            return (
                False,
                "Guardrail blocked place_order: explicit user confirmation ('yes' / 'confirm') is required.",
            )

        if pending.get("requires_reconfirmation"):
            if not tool_args.get("confirm_high_value"):
                return (
                    False,
                    "Guardrail blocked place_order: order exceeds ₹2,000 and requires confirm_high_value=true after explicit user re-confirmation.",
                )
            if not state.get("user_confirmed_high_value") and not is_explicit_confirmation(latest_text):
                return (
                    False,
                    "Guardrail blocked place_order: high-value (>₹2,000) order requires explicit re-confirmation.",
                )

    return True, None
