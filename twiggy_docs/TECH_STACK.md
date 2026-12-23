# Technology Stack

The project brief allows any stack and lists several alternatives. The following is the recommended stack for this implementation, not a strict requirement from the brief.

| Layer | Recommended choice | Reason |
|---|---|---|
| Frontend | React + TypeScript | Interactive chat and cart UI |
| Styling | Tailwind CSS | Fast consistent UI development |
| Commerce API | Python + FastAPI | Typed APIs and Python ecosystem |
| ORM | SQLAlchemy | Relational data access |
| Validation | Pydantic | Request/response and tool schemas |
| Database | PostgreSQL | Relational commerce data and transactions |
| Database hosting | Neon or Supabase | Managed PostgreSQL |
| MCP | FastMCP (Python) | Python MCP server implementation |
| Agent | LangGraph | Explicit stateful multi-step workflow |
| LLM | Gemini or Groq | Tool-calling model; select based on actual availability and evaluation |
| Streaming | SSE initially | Simple server-to-client streaming |
| Tests | Pytest | Backend, MCP, guardrail and integration tests |
| Observability | LangSmith | Agent traces and debugging |
| Packaging | Docker | Reproducible deployment |
| Deployment | Render for Python services; Vercel for frontend | Straightforward initial deployment |

## Dependency policy
- Pin dependency versions once a working baseline is tested.
- Do not install multiple overlapping agent frameworks without a clear need.
- Keep the MCP SDK and FastMCP versions compatible.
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
