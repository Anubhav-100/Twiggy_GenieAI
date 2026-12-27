from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import httpx
import uvicorn
from fastapi import FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel, Field

from agent.config import configure_langsmith, get_agent_settings
from agent.constraints import extract_constraints
from agent.graph.builder import build_genie_graph, create_async_checkpointer
from agent.llm import create_chat_model
from agent.mcp_client import TwiggyMcpClient
from agent.profile import fetch_verified_profile


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    thread_id: str | None = Field(default=None, max_length=128)


class ChatResponse(BaseModel):
    thread_id: str
    reply: str
    tool_trace: list[dict[str, Any]] = Field(default_factory=list)
    cart_summary: dict[str, Any] | None = None
    pending_preview: dict[str, Any] | None = None
    active_order: dict[str, Any] | None = None


def _extract_bearer(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header must use Bearer <token> format.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return parts[1].strip()


def _format_sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _extract_ai_text(content: Any) -> str:
    """Normalize AIMessage.content (plain string or Gemini/Groq content-block list) to text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts)
    return str(content) if content is not None else ""


def create_agent_app(
    model_factory: Callable[[], BaseChatModel] | None = None,
    mcp_client_factory: Callable[[str], TwiggyMcpClient] | None = None,
    profile_fetcher: Callable[[str], Awaitable[dict[str, Any]]] | None = None,
    checkpoint_db_path: str | None = None,
) -> FastAPI:
    """Create the FastAPI application serving Genie's async chat and SSE endpoints."""
    application = FastAPI(
        title="Twiggy Genie Agent API",
        version="0.1.0",
        description="LangGraph + MCP streaming agent API for Twiggy Genie.",
    )
    agent_settings = get_agent_settings()
    configure_langsmith(agent_settings)
    origins = [o.strip() for o in agent_settings.cors_origins.split(",") if o.strip()]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    get_model = model_factory or create_chat_model
    get_mcp = mcp_client_factory or (lambda token: TwiggyMcpClient(token=token))
    get_profile = profile_fetcher or fetch_verified_profile
    db_path = checkpoint_db_path or get_agent_settings().agent_checkpoint_db

    @application.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "twiggy-genie-agent"}

    async def _load_profile_or_401(token: str) -> dict[str, Any]:
        try:
            return await get_profile(token)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in {401, 403}:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or expired bearer token.",
                ) from exc
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to load user profile: {exc}",
            ) from exc

    @application.post("/api/agent/chat", response_model=ChatResponse)
    async def chat(
        payload: ChatRequest,
        authorization: str | None = Header(default=None),
    ) -> ChatResponse:
        token = _extract_bearer(authorization)
        profile = await _load_profile_or_401(token)
        thread_id = payload.thread_id or f"thread_{uuid.uuid4().hex[:12]}"
        constraints = extract_constraints(payload.message, profile=profile)

        async with get_mcp(token) as mcp_client:
            tools = await mcp_client.build_langchain_tools()
            model = get_model()
            async with create_async_checkpointer(db_path) as checkpointer:
                graph = build_genie_graph(model=model, tools=tools, checkpointer=checkpointer)
                result = await graph.ainvoke(
                    {
                        "messages": [HumanMessage(content=payload.message)],
                        "user_profile": profile,
                        "constraints": constraints.model_dump(),
                    },
                    config={"configurable": {"thread_id": thread_id}},
                )

        reply = ""
        for msg in reversed(result.get("messages", [])):
            if isinstance(msg, AIMessage) and msg.content:
                extracted = _extract_ai_text(msg.content)
                if extracted:
                    reply = extracted
                    break

        return ChatResponse(
            thread_id=thread_id,
            reply=reply,
            tool_trace=list(result.get("tool_trace") or []),
            cart_summary=result.get("cart_summary"),
            pending_preview=result.get("pending_preview"),
            active_order=result.get("active_order"),
        )

    @application.post("/api/agent/chat/stream")
    async def chat_stream(
        payload: ChatRequest,
        authorization: str | None = Header(default=None),
    ) -> StreamingResponse:
        token = _extract_bearer(authorization)
        profile = await _load_profile_or_401(token)
        thread_id = payload.thread_id or f"thread_{uuid.uuid4().hex[:12]}"
        constraints = extract_constraints(payload.message, profile=profile)

        async def event_generator() -> AsyncIterator[str]:
            seen_trace_count = 0
            try:
                async with get_mcp(token) as mcp_client:
                    tools = await mcp_client.build_langchain_tools()
                    model = get_model()
                    async with create_async_checkpointer(db_path) as checkpointer:
                        graph = build_genie_graph(model=model, tools=tools, checkpointer=checkpointer)
                        async for update in graph.astream(
                            {
                                "messages": [HumanMessage(content=payload.message)],
                                "user_profile": profile,
                                "constraints": constraints.model_dump(),
                            },
                            config={"configurable": {"thread_id": thread_id}},
                            stream_mode="updates",
                        ):
                            for node_name, node_payload in update.items():
                                if not isinstance(node_payload, dict):
                                    continue

                                trace = node_payload.get("tool_trace") or []
                                if len(trace) > seen_trace_count:
                                    for entry in trace[seen_trace_count:]:
                                        yield _format_sse("tool_call", entry)
                                    seen_trace_count = len(trace)

                                state_snapshot = {
                                    k: node_payload[k]
                                    for k in ("cart_summary", "pending_preview", "active_order")
                                    if k in node_payload
                                }
                                if state_snapshot:
                                    yield _format_sse("state", state_snapshot)

                                if node_name == "assistant":
                                    for msg in node_payload.get("messages", []):
                                        if isinstance(msg, AIMessage) and msg.content and not getattr(msg, "tool_calls", None):
                                            text = _extract_ai_text(msg.content)
                                            if text:
                                                yield _format_sse("message", {"content": text})

                yield _format_sse("done", {"thread_id": thread_id})
            except Exception as exc:
                yield _format_sse("error", {"detail": str(exc)})

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
        )

    return application


app = create_agent_app()

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)
