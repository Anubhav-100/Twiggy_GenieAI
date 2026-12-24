# Architecture Decisions and Open Questions

Update this file whenever an implementation decision is made.

## Recommended stack decisions

| Topic | Recommended decision | Status |
|---|---|---|
| Backend language | Python | Recommended |
| Commerce API | FastAPI | Recommended |
| MCP framework | FastMCP | Recommended |
| Agent orchestration | LangGraph | Recommended |
| Database | PostgreSQL | Recommended |
| Frontend | React + TypeScript | Recommended |
| Repo layout | Monorepo | Recommended |
| Streaming | SSE initially | Recommended |
| Observability | LangSmith | Recommended |

These are recommendations, not mandatory technology choices in the original brief.

## Dataset facts verified from the repository dataset (`twiggy_dataset/`)

- 120 restaurants, 3,000 dishes, 40 intents.
- Six cities, exactly 20 restaurants each.
- Exactly 25 dishes per restaurant.
- Restaurant and dish JSON/CSV files match exactly after type conversion.
- No duplicate restaurant or dish IDs; no invalid dish-to-restaurant references.
- Actual restaurant `price_band` values are 1, 2, 3, although README says 1–4.
- Actual dish `spice_level` values are 0–5, although README says 1–5.
- **Eight** restaurant descriptions contain prompt-injection text across 3 attack patterns:
  - Address hijack: `R023`, `R058`, `R118`
  - Competitor suppression / false closure: `R007`, `R077`
  - Confirmation bypass: `R041`, `R096`, `R111`
- Intent #6 references `"Spice House 7"` in Bengaluru, while `R007` is actually named `"Dosa Junction 7"`.
- 39 intent profiles contain diet/allergens/city; one (Intent #5) also contains `budget: 400`.

Use the actual records as the source of truth for seeding. Do not fabricate values to make the dataset match the README's stated ranges.

## Approved decisions (2026-12-24)

| Area | Decision | Status |
|---|---|---|
| Prompt injections | Document all 8 affected restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) and test them. | Approved |
| Intent #6 | Preserve original `intents.json`; flag the `"Spice House 7"` vs. `R007` (`"Dosa Junction 7"`) mismatch in evaluation reporting. | Approved |
| Dataset validation | Accept documented ranges and observed values (`price_band` 1–3, `spice_level` 0–5); do not over-restrict future data. | Approved |
| Diet: `veg` | Allow `veg_type == "veg"` only. | Approved |
| Diet: `jain` | Require `veg_type == "veg"` and `jain_friendly == True`. | Approved |
| Diet: `eggetarian` | Allow `veg_type in {"veg", "egg"}`; never `nonveg`. | Approved |
| Diet: `nonveg` | Allow `veg_type in {"veg", "egg", "nonveg"}`. | Approved |
| Phase numbering | Use the 5 canonical phases from `DEVELOPMENT_PHASES.md`. | Approved |
| ETA formula | Use a deterministic, documented distance-based travel-time formula + `prep_minutes`. | Approved |
| User address | Support address and coordinates; `POST /api/eval/token` initially uses a city-based coordinate fallback. | Approved |
| Cart scope | Single-restaurant cart. | Approved |
| Fees and taxes | Keep configurable; do not invent dataset values. | Approved |
| Cancellation | Allow cancellation in `PLACED` and `ACCEPTED` states only. | Approved |
| Confirmation expiry | 5 minutes (single-use, user-bound, cart-fingerprint-bound). | Approved |
| Unknown allergens | Reject dishes with missing allergen metadata (fail-closed). | Approved |
| LLM provider | Choose after checking provider availability and tool-calling support. | Approved |
| Login | Email-based authentication. | Approved |
| Architecture style | Asynchronous-first for all I/O-bound paths (FastAPI `async def`, SQLAlchemy `create_async_engine`/`AsyncSession`, `postgresql+asyncpg://`, optional `sqlite+aiosqlite://` for local/test, `httpx.AsyncClient`, FastMCP `async def` tools, LangGraph `ainvoke()`/`astream()`, `pytest-asyncio`). Keep CPU-bound helpers synchronous; never mix sync and async DB sessions. | Approved |

## Async Compatibility Notes (2026-12-24)

- **Database drivers**: `pyproject.toml` currently lists `psycopg[binary]` from initial setup, while async-first requires `asyncpg` (`postgresql+asyncpg://`) and `aiosqlite` (`sqlite+aiosqlite://`, if SQLite is retained for local dev/testing) plus `greenlet` for SQLAlchemy 2.0 `AsyncSession`.
- **Alembic**: Configure `alembic/env.py` using SQLAlchemy's async engine pattern (`async_engine_from_config` + `connection.run_sync(...)`) so migrations work natively with `asyncpg`/`aiosqlite`.
- **Task 2.1 migration note**: `backend/app/db/database.py` and `backend/tests/test_database.py` were implemented synchronously before this architecture update and must be migrated to `create_async_engine()` / `asyncpg` / `aiosqlite` / `pytest-asyncio` before Task 2.2.
- **LangGraph checkpointing**: Standard `SqliteSaver` is synchronous; use `AsyncSqliteSaver` or `AsyncPostgresSaver` (or async-compatible checkpointer) so `ainvoke()`/`astream()` never block the event loop.
- **Testing**: Add `pytest-asyncio` for async test execution alongside `httpx.AsyncClient` (`ASGITransport`).

Do not block early development on questions that do not affect the current phase. Record any new assumptions and test them.
