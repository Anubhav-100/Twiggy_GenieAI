# Technology Stack

The project brief allows any stack and lists several alternatives. The following is the recommended stack for this implementation, not a strict requirement from the brief.

| Layer | Recommended choice | Reason |
|---|---|---|
| Frontend | React + TypeScript | Interactive chat and cart UI |
| Styling | Tailwind CSS | Fast consistent UI development |
| Commerce API | Python + FastAPI (`async def`) | Typed async APIs and Python ecosystem |
| ORM | SQLAlchemy 2.0 Async (`create_async_engine`, `AsyncSession`) | Non-blocking relational data access |
| DB Drivers | `asyncpg` (PostgreSQL), `aiosqlite` (optional local/test SQLite) | Async-compatible database drivers |
| HTTP Client | `httpx.AsyncClient` | Non-blocking inter-service and test HTTP calls |
| Validation | Pydantic | Request/response and tool schemas |
| Database | PostgreSQL (`postgresql+asyncpg://`) | Relational commerce data and transactions |
| Database hosting | Neon or Supabase | Managed PostgreSQL |
| MCP | FastMCP (Python, `async def` tools) | Async Python MCP server implementation |
| Agent | LangGraph (`ainvoke`, `astream`) | Explicit stateful async multi-step workflow |
| LLM | Gemini or Groq (async client calls) | Tool-calling model; select based on actual availability and evaluation |
| Streaming | SSE initially | Simple async server-to-client streaming |
| Tests | Pytest + `pytest-asyncio` + `httpx.AsyncClient` | Async backend, MCP, guardrail and integration tests |
| Observability | LangSmith | Agent traces and debugging |
| Packaging | Docker | Reproducible deployment |
| Deployment | Render for Python services; Vercel for frontend | Straightforward initial deployment |

## Dependency policy
- Pin dependency versions once a working baseline is tested.
- Do not install multiple overlapping agent frameworks without a clear need.
- Keep the MCP SDK and FastMCP versions compatible, and verify async handler/client support against installed versions.
- Ensure SQLAlchemy async dependencies (`asyncpg`, `greenlet`, and `aiosqlite` if SQLite is retained for local dev/testing) and `pytest-asyncio` are installed before implementing Phase 1 database tasks.
- Verify current SDK APIs against their installed-version documentation.
- Use `.env.example` for variable names, never real secrets.
- Prefer a single LLM provider initially; add fallback providers only after the core flow works.

## Suggested environment variables
```env
DATABASE_URL=
JWT_SECRET=
LLM_PROVIDER=
LLM_API_KEY=
LANGSMITH_API_KEY=
LANGSMITH_TRACING=false
COMMERCE_API_BASE_URL=
MCP_SERVER_URL=
```

Add only variables actually used by the implementation. Never commit `.env`.
