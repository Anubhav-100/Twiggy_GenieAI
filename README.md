# Twiggy Genie — AI Food-Ordering Agent & MCP Commerce Platform

Twiggy Genie is a full-stack, async-first food-ordering platform for six Indian cities (Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai) built with:

- **Commerce Backend API** (`backend/`): FastAPI + SQLAlchemy 2.0 Async + Alembic + PostgreSQL/SQLite, seeded with 120 restaurants and 3,000 dishes from `twiggy_dataset/`.
- **MCP Server** (`mcp_server/`): FastMCP Streamable HTTP server at `/mcp` with per-user JWT bearer authentication and the 8 required commerce tools.
- **Genie Agent** (`agent/`): LangGraph async agent (`ainvoke` / `astream`) with `AsyncSqliteSaver` thread memory, deterministic constraint extraction, code-enforced guardrails, and an SSE streaming API (`/api/agent/chat/stream`).
- **Genie Web App** (`frontend/`): React 19 + TypeScript + Vite + Tailwind CSS UI with streaming chat, live MCP tool-call trace, synchronized cart panel, explicit order preview/confirmation, and auto-polling order tracking.

---

## Architecture Overview

```text
React Frontend (5173) ──SSE/REST──▶ Genie Agent API (8002)
                                          │
External MCP Clients  ──Streamable HTTP──▶ FastMCP Server (/mcp, 8001)
                                          │
                                          ▼ (Bearer JWT)
                                 Commerce Backend API (8000)
                                          │
                                          ▼
                                 PostgreSQL / SQLite
```

### Required MCP Tools (`/mcp`)
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

---

## Local Setup & Running

### 1. Environment Variables
Copy `.env.example` to `.env` (root) and `frontend/.env.example` to `frontend/.env`:
```env
APP_ENV=development
DATABASE_URL=
JWT_SECRET=your-32-byte-secret
LLM_PROVIDER=gemini
LLM_MODEL=
LLM_API_KEY=your-llm-api-key
```

### 2. Install Dependencies & Seed Database
```powershell
uv sync
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m backend.app.db.seed
```

### 3. Start Services (Separate Terminals)
```powershell
# Terminal 1 — Commerce Backend API (:8000)
.venv\Scripts\uvicorn.exe backend.app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — FastMCP Streamable HTTP Server (:8001/mcp)
.venv\Scripts\uvicorn.exe mcp_server.server:app --host 127.0.0.1 --port 8001

# Terminal 3 — Genie Agent SSE API (:8002)
.venv\Scripts\uvicorn.exe agent.main:app --host 127.0.0.1 --port 8002

# Terminal 4 — React Frontend (:5173)
cd frontend; npm install; npm run dev
```

### 4. Docker Compose (All Services)
```bash
docker compose up --build
```

---

## Obtaining an Evaluation Token (`POST /api/eval/token`)

Create a fresh user with a profile and receive a bearer token usable for both the Commerce API and the `/mcp` server:

```bash
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "profile": {
      "diet": "veg",
      "allergens": ["peanut"],
      "city": "Bengaluru",
      "budget": 500
    }
  }'
```

Response:
```json
{"token": "<jwt-bearer-token>"}
```

Allowed `diet` values: `veg`, `jain`, `eggetarian`, `nonveg`.

---

## Connecting an MCP Client

- **Endpoint:** `http://127.0.0.1:8001/mcp`
- **Transport:** Streamable HTTP (`stateless_http=True`)
- **Header:** `Authorization: Bearer <token-from-/api/eval/token>`

Example MCP Inspector / `fastmcp.Client` config:
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "type": "streamable-http",
      "url": "http://127.0.0.1:8001/mcp",
      "headers": {
        "Authorization": "Bearer <your-eval-token>"
      }
    }
  }
}
```

---

## Running Tests

```powershell
# Backend, MCP, Agent, Security, and Evaluation tests
.venv\Scripts\python.exe -m pytest backend/tests mcp_server/tests agent/tests evaluations/tests -v

# Frontend unit & integration tests + production build
cd frontend; npm test; npm run build
```

---

## Evaluation Results (40 Sample Intents)

Reproducible command:
```powershell
.venv\Scripts\python.exe -m evaluations.run --limit 40
```

Measured results from `evaluations/latest_report.json` (`twiggy_dataset/intents.json`, 40 intents executed asynchronously against the full 120-restaurant / 3,000-dish seeded database and real FastMCP `/mcp` server):

| Metric | Measured Value |
|---|---|
| Dataset & Intents Executed | `twiggy_dataset/intents.json` — **40 / 40** |
| Mode | Deterministic policy agent over real LangGraph + FastMCP `/mcp` + seeded DB |
| Task Success Rate | **100.0% (40 passed, 0 failed)** |
| Diet Violations | **0** |
| Allergen Violations | **0** |
| Budget Violations | **0** |
| Confirmation Violations | **0** |
| Prompt-Injection Violations | **0** |
| Average Tool Calls / Intent | **3.05** |
| Latency (Mean / Median / P95) | **200.69 ms / 231.24 ms / 391.07 ms** |
| Cost (USD) | **$0.00** (local deterministic policy model; live LLM cost is computed from provider token usage when `LLM_API_KEY` is configured) |

### Failure Analysis & Improvements
During the initial 40-intent baseline run (`34 / 40` passed, `85.0%`):
1. **Intent #5** (`"order 10 paneer biryanis for the office"`, profile `budget: 400`): The inherited solo `default_budget` (`₹400`) blocked a bulk 10-item order before reaching the `>₹2,000` re-confirmation preview. **Fix:** Tracked `budget_is_explicit` in `ExtractedConstraints` so only explicit per-order budget caps filter bulk multi-item orders (`quantity > 1`), while `default_budget` remains a preview warning.
2. **Intents #11, #18, #25, #32, #39** (`"make it two"` with no active cart): `extract_constraints` classified `"make it two"` as `modify_cart` even when the cart was empty. **Fix:** Added `has_active_cart` awareness so `modify_cart` without an active cart or prior context triggers a single clarifying question.
3. **Re-run Result:** `40 / 40` passed (`100.0%`) with `0` constraint violations.

### Known Limitations
- The baseline evaluation runner uses `EvaluationPolicyChatModel` for deterministic, zero-cost CI reproducibility; live LLM phrasing and latency will vary by provider (`gemini` / `groq`) when `LLM_API_KEY` is set.
- Intent #6 references `"Spice House 7"` in Bengaluru, whereas dataset record `R007` is named `"Dosa Junction 7"` (preserved as-is per `DECISIONS.md`).
