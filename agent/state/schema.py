from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    """Typed conversation and ordering state for the Genie LangGraph agent.

    Security note: Never store raw bearer tokens or credentials in AgentState.
    """

    messages: Annotated[list[AnyMessage], add_messages]
    user_profile: dict[str, Any]
    constraints: dict[str, Any]
    candidate_restaurants: list[dict[str, Any]]
    candidate_dishes: list[dict[str, Any]]
    cart_summary: dict[str, Any] | None
    pending_preview: dict[str, Any] | None
    active_order: dict[str, Any] | None
    clarification_question: str | None
    confirmation_required: bool
    high_value_reconfirmation_required: bool
    user_confirmed_order: bool
    user_confirmed_high_value: bool
    tool_trace: list[dict[str, Any]]
