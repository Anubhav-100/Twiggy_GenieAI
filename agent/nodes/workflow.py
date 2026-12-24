from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool

from agent.guardrails import sanitize_tool_payload_for_model, validate_tool_call_guardrails
from agent.prompts.system import build_system_context
from agent.state.schema import AgentState


def _parse_tool_output(raw_content: Any) -> dict[str, Any] | None:
    if isinstance(raw_content, dict):
        return raw_content
    if isinstance(raw_content, str):
        try:
            parsed = json.loads(raw_content)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return None
    return None


def make_assistant_node(
    model: BaseChatModel,
    tools: Sequence[BaseTool],
):
    """Create the async assistant node that invokes the tool-bound chat model."""
    bound_model = model.bind_tools(list(tools)) if tools else model

    async def assistant_node(state: AgentState) -> dict[str, Any]:
        system_prompt = build_system_context(
            user_profile=state.get("user_profile"),
            constraints=state.get("constraints"),
            cart_summary=state.get("cart_summary"),
            pending_preview=state.get("pending_preview"),
        )
        messages = [SystemMessage(content=system_prompt), *state.get("messages", [])]
        response = await bound_model.ainvoke(messages)
        return {"messages": [response]}

    return assistant_node


def make_tools_node(tools: Sequence[BaseTool]):
    """Create an async tool execution node that tracks structured state and tool traces."""
    tools_by_name = {tool.name: tool for tool in tools}

    async def tools_node(state: AgentState) -> dict[str, Any]:
        messages = state.get("messages", [])
        if not messages:
            return {}
        last_message = messages[-1]
        tool_calls = getattr(last_message, "tool_calls", None) or []
        if not tool_calls:
            return {}

        new_messages: list[ToolMessage] = []
        trace = list(state.get("tool_trace", []))
        updates: dict[str, Any] = {}

        for call in tool_calls:
            tool_name = call.get("name", "")
            tool_args = call.get("args") or {}
            tool_call_id = call.get("id") or tool_name
            tool = tools_by_name.get(tool_name)

            if tool is None:
                err = {"error": True, "tool": tool_name, "detail": f"Unknown tool: {tool_name}"}
                raw_result = json.dumps(err)
                status = "error"
                parsed = err
            else:
                allowed, block_reason = validate_tool_call_guardrails(tool_name, tool_args, state)
                if not allowed:
                    parsed = {
                        "error": True,
                        "tool": tool_name,
                        "detail": block_reason or "Blocked by agent guardrail.",
                    }
                    raw_result = json.dumps(parsed)
                    status = "error"
                else:
                    try:
                        raw_result = await tool.ainvoke(tool_args)
                        parsed = _parse_tool_output(raw_result)
                        if isinstance(parsed, dict):
                            parsed = sanitize_tool_payload_for_model(tool_name, parsed)
                            raw_result = json.dumps(parsed, ensure_ascii=False)
                        status = "error" if (parsed and parsed.get("error")) else "success"
                    except Exception as exc:
                        parsed = {"error": True, "tool": tool_name, "detail": str(exc)}
                        raw_result = json.dumps(parsed)
                        status = "error"

            content_str = raw_result if isinstance(raw_result, str) else json.dumps(raw_result)
            new_messages.append(
                ToolMessage(
                    content=content_str,
                    name=tool_name,
                    tool_call_id=tool_call_id,
                )
            )
            trace.append(
                {
                    "tool": tool_name,
                    "args": tool_args,
                    "status": status,
                    "result": parsed if parsed is not None else content_str,
                }
            )

            if status == "success" and isinstance(parsed, dict):
                if tool_name == "search_restaurants":
                    updates["candidate_restaurants"] = parsed.get("restaurants", [])
                elif tool_name == "get_menu":
                    updates["candidate_dishes"] = parsed.get("dishes", [])
                elif tool_name in {"add_to_cart", "view_cart"}:
                    updates["cart_summary"] = parsed
                    updates["pending_preview"] = None
                    updates["confirmation_required"] = False
                elif tool_name == "preview_order":
                    updates["pending_preview"] = parsed
                    updates["confirmation_required"] = True
                    updates["high_value_reconfirmation_required"] = bool(
                        parsed.get("requires_reconfirmation", False)
                    )
                elif tool_name in {"place_order", "track_order", "cancel_order"}:
                    updates["active_order"] = parsed
                    if tool_name == "place_order":
                        updates["pending_preview"] = None
                        updates["confirmation_required"] = False
                        updates["high_value_reconfirmation_required"] = False
                        updates["cart_summary"] = None

        updates["messages"] = new_messages
        updates["tool_trace"] = trace
        return updates

    return tools_node


def route_after_assistant(state: AgentState) -> Literal["tools", "__end__"]:
    """Route to tool execution if the assistant requested tool calls, otherwise finish."""
    messages = state.get("messages", [])
    if not messages:
        return "__end__"
    last = messages[-1]
    if isinstance(last, AIMessage) and getattr(last, "tool_calls", None):
        return "tools"
    return "__end__"
