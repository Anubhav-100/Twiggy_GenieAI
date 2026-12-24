# Architecture

## 1. High-level components

### A. Twiggy Commerce Backend
Owns persistent commerce data and business rules:
- users and profiles
- restaurants and dishes
- carts and cart items
- orders and order items
- order lifecycle simulator
- confirmation records
- eligibility and safety validation

Recommended implementation: FastAPI (`async def` routes) + SQLAlchemy 2.0 Async (`create_async_engine` / `AsyncSession`) + PostgreSQL (`asyncpg`, with `aiosqlite` only if SQLite is used for local dev/testing).

### B. Twiggy MCP Server
Exposes the commerce capabilities as MCP tools over Streamable HTTP at `/mcp`.
- Authenticates each request using a bearer token.
- Resolves the authenticated user from the token.
- Calls the Commerce API/service layer.
- Returns typed, structured results.
- Does not duplicate commerce business logic.

Recommended implementation: FastMCP with `async def` tool handlers and `httpx.AsyncClient` / `AsyncSession`.

### C. Genie Agent
A LangGraph-based agent that:
- receives the user's natural-language request
- uses the user's verified profile context
- chooses and calls MCP tools
- manages multi-turn conversation state
- asks clarifying questions when needed
- shows cart preview and waits for explicit approval
- never bypasses backend validations

### D. Genie Frontend
React web application:
- chat interface
- streamed assistant messages
- visible tool-call trace
- live cart panel
- confirmation and order status UI

## 2. Component boundaries

```text
User / External MCP Client
          |
          | Genie UI requests             External MCP requests
          v                                      |
React Frontend                                   |
          |                                      |
          v                                      v
Genie Agent (LangGraph)                    FastMCP Server
          |                                      |
          | MCP client connection                |
          +-------------------> FastMCP Server <-+
                                  |
                                  | authenticated internal API calls
                                  v
                         FastAPI Commerce API
                                  |
                                  v
                         Service / Domain Layer
                                  |
                                  v
                              PostgreSQL
```

The agent should consume the same MCP tool contract as external clients. Avoid a separate hidden set of agent-only commerce functions that can bypass the MCP interface. Backend services may be shared internally by REST routes and MCP tool handlers.

## 3. Suggested repository layout

```text
twiggy-genie/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   └── tests/
├── mcp_server/
│   ├── auth/
│   ├── tools/
│   ├── schemas/
│   └── server.py
├── agent/
│   ├── graph/
│   ├── nodes/
│   ├── prompts/
│   ├── state/
│   └── main.py
├── frontend/
├── dataset/
├── evaluations/
├── docs/
├── .env.example
├── docker-compose.yml
├── README.md
└── ARCHITECTURE.md
```

A monorepo is a recommendation, not a requirement. Keep components independently testable and deployable.

## 4. Key flows

### Food ordering
1. User sends request.
2. Agent extracts constraints and checks for missing/ambiguous information.
3. Agent calls `search_restaurants`.
4. Agent calls `get_menu` for candidates.
5. Agent filters/recommends eligible dishes.
6. User selects an item; agent calls `add_to_cart`.
7. Agent calls `view_cart` and `preview_order`.
8. UI displays a complete cart preview.
9. Agent waits for explicit user approval.
10. After approval, agent calls `place_order` with the confirmation ID.
11. User can call `track_order`.

### External MCP client
1. Client obtains a test token through `/api/eval/token` or signs in.
2. Client connects to `/mcp` using bearer authentication.
3. Client discovers and invokes the eight tools.
4. MCP server derives user identity from the validated token.
5. Commerce API applies the same authorization and business rules.

## 5. Design principles
- **Asynchronous-first I/O**: Use `async`/`await` across all I/O-bound boundaries (database queries via SQLAlchemy `AsyncSession` + `asyncpg`/`aiosqlite`, FastAPI `async def` endpoints, `httpx.AsyncClient` for HTTP/inter-service calls, `async def` MCP tool handlers, LangGraph `ainvoke()`/`astream()`, async LLM calls, SSE streaming, and React async `fetch`/stream consumers).
- **Do not block the event loop**: Never mix synchronous and asynchronous database sessions, never run blocking DB or sync HTTP calls inside `async def` handlers/tools, and use `async with` for async resource lifecycle management. Keep purely CPU-bound/computational helpers synchronous without unnecessary async wrappers.
- Single source of truth for commerce state: PostgreSQL and backend services.
- MCP is an interface, not a second business-logic implementation.
- LLM output is untrusted input.
- User identity comes from authentication, never from model-supplied IDs.
- Confirmation is stateful, user-bound, expiring, and single-use.
- Keep data retrieval deterministic; use the LLM for language understanding and orchestration, not for authoritative prices or eligibility.
