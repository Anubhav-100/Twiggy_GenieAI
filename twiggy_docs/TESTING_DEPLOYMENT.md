# Testing and Deployment

## 1. Testing layers
### Unit tests
- eligibility and allergen normalization
- ETA calculation
- pricing and totals
- confirmation validation
- order transition rules

### API integration tests
- Use `pytest-asyncio` and `httpx.AsyncClient` (with `ASGITransport`) for asynchronous endpoint and `AsyncSession` database testing.
- evaluation token creation
- signup/login/profile
- restaurant and menu retrieval
- cart ownership and updates
- preview/place order
- tracking/cancellation

### MCP tests
- Run asynchronously with `pytest-asyncio` and an async MCP client
- tool discovery and schemas
- bearer auth
- all eight tool calls
- Streamable HTTP `/mcp`
- confirmation failure cases
- real MCP Inspector/client test

### Agent tests
- Execute graphs asynchronously via `ainvoke()` / `astream()`
- direct request to tool flow
- multi-turn edits
- ambiguity clarification
- explicit confirmation requirement
- prompt-injection resilience

### Frontend tests
- Async HTTP (`fetch`) and SSE streaming display
- tool trace and asynchronous tool-call updates
- cart updates
- preview/confirmation interaction
- order tracking updates and reconnect behavior

## 2. Local development
Use separate processes or a documented orchestration command for:
- PostgreSQL
- FastAPI Commerce API
- FastMCP server
- Genie agent/API
- React frontend

Add exact commands after the selected project tooling is implemented. Do not leave placeholder commands in the final README.

## 3. Environment and secrets
- Keep `.env` out of Git.
- Commit `.env.example` with empty placeholders.
- Use separate development and production credentials.
- Rotate any accidentally exposed credentials.
- Do not log bearer tokens or full authorization headers.

## 4. Deployment
Possible deployment:
- PostgreSQL: Neon/Supabase.
- Python API and MCP services: Render or another host supporting persistent HTTP services.
- React frontend: Vercel or equivalent.

Confirm the host supports the required Streamable HTTP behavior and does not strip Authorization headers. Test the deployed `/mcp` endpoint using a real MCP client.

## 5. Final smoke test
1. Obtain a token from `/api/eval/token`.
2. Connect an MCP client to `/mcp` with the bearer token.
3. Search restaurants in the token profile's city.
4. Get a menu.
5. Add an eligible dish.
6. View cart.
7. Preview order.
8. Attempt placement with invalid ID and verify rejection.
9. Place with valid, unexpired ID after explicit approval.
10. Track the order.
11. Verify another user's token cannot access this order.
