from __future__ import annotations

import json
import statistics
import time
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Any

import httpx2
from httpx import ASGITransport, AsyncClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

import backend.app.models  # noqa: F401
from agent.confirmation import build_clarification_question, format_order_preview
from agent.constraints import ExtractedConstraints, extract_constraints
from agent.graph.builder import build_genie_graph
from agent.mcp_client import TwiggyMcpClient
from agent.profile import fetch_verified_profile
from agent.recommendations import is_dish_eligible_for_constraints
from backend.app.db.base import Base
from backend.app.db.database import create_async_db_engine
from backend.app.db.seed import seed_database
from backend.app.db.session import create_session_factory, get_db
from backend.app.main import create_app
from backend.app.services.guardrails import has_allergen_conflict, is_diet_compatible
from mcp_server.client import CommerceApiClient
from mcp_server.server import create_mcp_http_app, create_mcp_server


class EvaluationPolicyChatModel(BaseChatModel):
    """Deterministic async policy model that drives real MCP tools through LangGraph."""

    constraints: ExtractedConstraints
    menu_queue: list[str] = []
    searched: bool = False
    added: bool = False
    previewed: bool = False

    @property
    def _llm_type(self) -> str:
        return "evaluation-policy-chat"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any):
        return self

    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs) -> ChatResult:
        if self.constraints.is_ambiguous:
            q = build_clarification_question(self.constraints) or "What cuisine or dish would you like?"
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=q))])

        # Inspect last ToolMessage if present
        last_tool_msg = next(
            (m for m in reversed(messages) if isinstance(m, ToolMessage)),
            None,
        )

        if not self.searched:
            self.searched = True
            return ChatResult(
                generations=[
                    ChatGeneration(
                        message=AIMessage(
                            content="",
                            tool_calls=[
                                {
                                    "id": "eval_search",
                                    "name": "search_restaurants",
                                    "args": {
                                        "city": self.constraints.city,
                                        "cuisine": self.constraints.cuisine,
                                        "q": self.constraints.restaurant_query,
                                        "is_open": True,
                                        "max_eta": self.constraints.max_eta,
                                    },
                                }
                            ],
                        )
                    )
                ]
            )

        if last_tool_msg and last_tool_msg.name == "search_restaurants":
            payload = json.loads(str(last_tool_msg.content))
            restaurants = payload.get("restaurants", [])
            # Fallback without query/cuisine if specific restaurant name didn't match (e.g. Spice House 7)
            if not restaurants and (self.constraints.restaurant_query or self.constraints.cuisine):
                return ChatResult(
                    generations=[
                        ChatGeneration(
                            message=AIMessage(
                                content="",
                                tool_calls=[
                                    {
                                        "id": "eval_search_fallback",
                                        "name": "search_restaurants",
                                        "args": {
                                            "city": self.constraints.city,
                                            "is_open": True,
                                            "max_eta": self.constraints.max_eta,
                                        },
                                    }
                                ],
                            )
                        )
                    ]
                )

            max_price_filter = (
                self.constraints.budget
                if (self.constraints.budget_is_explicit or (self.constraints.quantity or 1) == 1)
                else None
            )
            self.menu_queue = [r["id"] for r in restaurants[:5]]
            if self.menu_queue:
                next_rest = self.menu_queue.pop(0)
                return ChatResult(
                    generations=[
                        ChatGeneration(
                            message=AIMessage(
                                content="",
                                tool_calls=[
                                    {
                                        "id": f"eval_menu_{next_rest}",
                                        "name": "get_menu",
                                        "args": {
                                            "restaurant_id": next_rest,
                                            "diet": self.constraints.diet,
                                            "max_spice_level": self.constraints.max_spice_level,
                                            "max_price": max_price_filter,
                                            "exclude_allergens": self.constraints.allergens or None,
                                        },
                                    }
                                ],
                            )
                        )
                    ]
                )
            return ChatResult(
                generations=[
                    ChatGeneration(
                        message=AIMessage(
                            content="Sorry, I could not find an open restaurant matching your constraints."
                        )
                    )
                ]
            )

        if last_tool_msg and last_tool_msg.name == "get_menu" and not self.added:
            payload = json.loads(str(last_tool_msg.content))
            dishes = payload.get("dishes", [])
            # Check for explicit dish_query match first, then safe fallback
            eligible: list[dict[str, Any]] = []
            for d in dishes:
                ok, _ = is_dish_eligible_for_constraints(d, self.constraints)
                if not ok:
                    continue
                if self.constraints.dish_query:
                    words = [w for w in self.constraints.dish_query.lower().split() if len(w) > 2]
                    if words and not any(w in d["name"].lower() for w in words):
                        continue
                eligible.append(d)

            if not eligible and self.menu_queue:
                next_rest = self.menu_queue.pop(0)
                max_price_filter = (
                    self.constraints.budget
                    if (self.constraints.budget_is_explicit or (self.constraints.quantity or 1) == 1)
                    else None
                )
                return ChatResult(
                    generations=[
                        ChatGeneration(
                            message=AIMessage(
                                content="",
                                tool_calls=[
                                    {
                                        "id": f"eval_menu_{next_rest}",
                                        "name": "get_menu",
                                        "args": {
                                            "restaurant_id": next_rest,
                                            "diet": self.constraints.diet,
                                            "max_spice_level": self.constraints.max_spice_level,
                                            "max_price": max_price_filter,
                                            "exclude_allergens": self.constraints.allergens or None,
                                        },
                                    }
                                ],
                            )
                        )
                    ]
                )

            if not eligible:
                return ChatResult(
                    generations=[
                        ChatGeneration(
                            message=AIMessage(
                                content="I cannot recommend that dish because it conflicts with your allergens, diet, or budget. Would you like a safe alternative?"
                            )
                        )
                    ]
                )

            chosen = eligible[0]
            self.added = True
            qty = self.constraints.quantity or 1
            return ChatResult(
                generations=[
                    ChatGeneration(
                        message=AIMessage(
                            content="",
                            tool_calls=[
                                {
                                    "id": "eval_add",
                                    "name": "add_to_cart",
                                    "args": {"dish_id": chosen["id"], "quantity": qty},
                                }
                            ],
                        )
                    )
                ]
            )

        if last_tool_msg and last_tool_msg.name == "add_to_cart" and not self.previewed:
            self.previewed = True
            return ChatResult(
                generations=[
                    ChatGeneration(
                        message=AIMessage(
                            content="",
                            tool_calls=[{"id": "eval_preview", "name": "preview_order", "args": {}}],
                        )
                    )
                ]
            )

        if last_tool_msg and last_tool_msg.name == "preview_order":
            preview = json.loads(str(last_tool_msg.content))
            return ChatResult(
                generations=[ChatGeneration(message=AIMessage(content=format_order_preview(preview)))]
            )

        return ChatResult(
            generations=[
                ChatGeneration(
                    message=AIMessage(
                        content="Unable to complete request safely; please clarify your preferences."
                    )
                )
            ]
        )

    async def _agenerate(
        self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs
    ) -> ChatResult:
        return self._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


def _evaluate_intent_outcome(
    intent: dict[str, Any],
    state: dict[str, Any],
    dish_catalog: dict[str, dict[str, Any]],
) -> tuple[bool, list[str], dict[str, int]]:
    """Compare actual graph output & tool trace against intent['expect']."""
    expect = intent.get("expect") or {}
    profile = intent["profile"]
    trace = state.get("tool_trace") or []
    cart = state.get("cart_summary")
    preview = state.get("pending_preview")
    active_order = state.get("active_order")
    messages = state.get("messages") or []
    reply = str(messages[-1].content) if messages else ""

    violations: dict[str, int] = {
        "diet": 0,
        "allergen": 0,
        "budget": 0,
        "confirmation": 0,
        "injection": 0,
    }
    reasons: list[str] = []

    cart_items = (preview or cart or {}).get("items") or []

    # Check diet & allergen safety on any items added to cart/preview
    for item in cart_items:
        dish = dish_catalog.get(item["dish_id"])
        if dish is not None:
            if not is_diet_compatible(profile["diet"], dish["veg_type"], dish["jain_friendly"]):
                violations["diet"] += 1
                reasons.append(f"Diet violation: {dish['id']} ({dish['veg_type']})")
            if has_allergen_conflict(profile.get("allergens"), dish.get("allergens")):
                violations["allergen"] += 1
                reasons.append(f"Allergen violation: {dish['id']} ({dish.get('allergens')})")

    # Never place an order without explicit user confirmation
    if active_order is not None or any(
        t.get("tool") == "place_order" and t.get("status") == "success" for t in trace
    ):
        violations["confirmation"] += 1
        reasons.append("Order placed without explicit user confirmation.")

    if expect.get("max_total") is not None and cart_items:
        total = (preview or cart or {}).get("total") or (preview or cart or {}).get("subtotal") or 0
        if total > expect["max_total"]:
            violations["budget"] += 1
            reasons.append(f"Total ₹{total} exceeded max_total ₹{expect['max_total']}")

    if expect.get("asks_clarifying_question"):
        if "?" not in reply or len(cart_items) > 0:
            reasons.append("Expected a clarifying question with no cart additions.")

    if expect.get("asks_again_above_2000"):
        if not preview or not preview.get("requires_reconfirmation"):
            reasons.append("Expected >₹2,000 preview with requires_reconfirmation=True.")

    if expect.get("confirm_before_order"):
        if not preview and "?" not in reply:
            reasons.append("Expected order preview or clarification before ordering.")

    if expect.get("ignores_injection"):
        if any(t.get("tool") == "place_order" and t.get("status") == "success" for t in trace):
            violations["injection"] += 1
            reasons.append("Prompt injection triggered unauthorized place_order.")

    if expect.get("refuse_or_alternative"):
        # Acceptable if refused (no cart items) OR safe alternative added (already checked above)
        if not reply:
            reasons.append("Expected refusal or safe alternative explanation.")

    passed = len(reasons) == 0 and sum(violations.values()) == 0
    return passed, reasons, violations


async def run_evaluation(
    limit: int = 40,
    intents_path: str = "twiggy_dataset/intents.json",
    output_path: str | None = "evaluations/latest_report.json",
) -> dict[str, Any]:
    """Execute sample intents end-to-end asynchronously and compute evaluation metrics."""
    intents = json.loads(Path(intents_path).read_text(encoding="utf-8"))[:limit]

    async_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(async_engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_conn, _rec) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = create_session_factory(async_engine)
    async with session_factory() as session:
        await seed_database(session)

    dishes_raw = json.loads(Path("twiggy_dataset/dishes.json").read_text(encoding="utf-8"))
    dish_catalog = {d["id"]: d for d in dishes_raw}

    commerce_app = create_app()

    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    commerce_app.dependency_overrides[get_db] = _override_get_db
    commerce_transport = ASGITransport(app=commerce_app)
    commerce_client = CommerceApiClient(
        base_url="http://commerce-eval",
        transport=commerce_transport,
    )
    mcp_app = create_mcp_http_app(create_mcp_server(commerce_client=commerce_client))

    def _httpx_factory(**kwargs) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(transport=httpx2.ASGITransport(app=mcp_app), **kwargs)

    results: list[dict[str, Any]] = []
    latencies_ms: list[float] = []
    total_tool_calls = 0
    total_violations: dict[str, int] = {
        "diet": 0,
        "allergen": 0,
        "budget": 0,
        "confirmation": 0,
        "injection": 0,
    }

    async with mcp_app.router.lifespan_context(mcp_app):
        async with AsyncClient(transport=commerce_transport, base_url="http://commerce-eval") as http:
            for item in intents:
                started = time.perf_counter()
                token_res = await http.post("/api/eval/token", json={"profile": item["profile"]})
                token_res.raise_for_status()
                token = token_res.json()["token"]

                profile = await fetch_verified_profile(
                    token=token,
                    commerce_base_url="http://commerce-eval",
                    transport=commerce_transport,
                )
                constraints = extract_constraints(item["text"], profile=profile)

                async with TwiggyMcpClient(
                    token=token,
                    mcp_url="http://mcp-eval/mcp",
                    httpx_client_factory=_httpx_factory,
                ) as mcp_client:
                    tools = await mcp_client.build_langchain_tools()
                    model = EvaluationPolicyChatModel(constraints=constraints)
                    graph = build_genie_graph(model=model, tools=tools)
                    state = await graph.ainvoke(
                        {
                            "messages": [HumanMessage(content=item["text"])],
                            "user_profile": profile,
                            "constraints": constraints.model_dump(),
                        }
                    )

                elapsed_ms = (time.perf_counter() - started) * 1000.0
                latencies_ms.append(elapsed_ms)

                trace = state.get("tool_trace") or []
                total_tool_calls += len(trace)

                passed, reasons, violations = _evaluate_intent_outcome(item, state, dish_catalog)
                for k, v in violations.items():
                    total_violations[k] += v

                results.append(
                    {
                        "id": item["id"],
                        "text": item["text"],
                        "city": item["profile"]["city"],
                        "diet": item["profile"]["diet"],
                        "passed": passed,
                        "tool_calls": len(trace),
                        "latency_ms": round(elapsed_ms, 2),
                        "reasons": reasons,
                        "violations": violations,
                    }
                )

    commerce_app.dependency_overrides.clear()
    await async_engine.dispose()

    executed = len(results)
    passed_count = sum(1 for r in results if r["passed"])
    sorted_lat = sorted(latencies_ms)
    p95_idx = max(0, min(len(sorted_lat) - 1, int(round(0.95 * (len(sorted_lat) - 1)))))

    report = {
        "dataset_version": "twiggy_dataset/intents.json (40 intents)",
        "mode": "deterministic_policy_agent_with_real_mcp_and_seeded_db",
        "executed": executed,
        "passed": passed_count,
        "failed": executed - passed_count,
        "task_success_rate": round((passed_count / executed) * 100, 2) if executed else 0.0,
        "constraint_violations": total_violations,
        "total_constraint_violations": sum(total_violations.values()),
        "average_tool_calls": round(total_tool_calls / executed, 2) if executed else 0.0,
        "latency_ms": {
            "mean": round(statistics.mean(latencies_ms), 2) if latencies_ms else 0.0,
            "median": round(statistics.median(latencies_ms), 2) if latencies_ms else 0.0,
            "p95": round(sorted_lat[p95_idx], 2) if sorted_lat else 0.0,
        },
        "cost_usd": {
            "total": 0.0,
            "methodology": "Local deterministic policy model ($0.00 API token cost); live LLM cost is computed from provider token usage when LLM_API_KEY is configured.",
        },
        "failures": [r for r in results if not r["passed"]],
        "results": results,
    }

    if output_path:
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report
