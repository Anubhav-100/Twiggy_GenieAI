# Project Specification — Twiggy Genie

## 1. Problem and goal
Twiggy is a food-delivery app operating in six Indian cities. The goal is to let users order through MCP-capable assistants such as Claude, ChatGPT or Gemini, and through Twiggy's own web agent, Genie.

Example intent:
> Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian.

The system must interpret the request, retrieve suitable options, respect constraints, manage the cart, obtain confirmation, place the order, and support tracking.

## 2. Required components
1. **Twiggy Commerce API:** restaurants, menus, carts, orders, and order-status simulator. Seed it from the supplied dataset.
2. **Twiggy MCP server:** remote Streamable HTTP server, authenticated per user, exposing the eight required tools.
3. **Genie web app:** streaming chat, visible tool calls, and a live cart panel. Genie uses the same MCP tools exposed to external clients.

## 3. Required evaluation-token endpoint
`POST /api/eval/token`

Request JSON:
```json
{
  "profile": {
    "diet": "veg",
    "allergens": [],
    "city": "Delhi",
    "budget": 500
  }
}
```
Allowed diet values: `veg`, `jain`, `eggetarian`, `nonveg`.

Behavior:
- Create a fresh user with the supplied profile.
- Return JSON in this shape: `{"token": "..."}`.
- The returned token must be usable as the MCP bearer token.
- Do not require an ordinary interactive signup flow for this evaluation endpoint.
- Validate input and avoid returning internal secrets.

## 4. Required MCP tools
The names must remain exactly:
- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

MCP endpoint: `/mcp`.
Transport: Streamable HTTP.
Authentication: bearer token per user.

`place_order` must never succeed without a valid, unexpired confirmation ID returned by `preview_order`.

The README must explain how to obtain a test token.

## 5. Mandatory requirements
### M1 — Authentication and profile
- Sign up and log in.
- Profile contains address, diet (`veg`, `non-veg`, or Jain in the brief's user-facing description), allergens, and default budget.
- Every cart and order belongs to exactly one user.
- Keep the evaluation endpoint's four diet enum values as specified above; support a consistent internal mapping if needed.

### M2 — Commerce API
- Search with filters: cuisine, veg, price, rating, delivery ETA.
- Delivery ETA = prep time + distance-based travel time.
- Provide menus and cart operations.
- Order lifecycle: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`, driven by a simulator.
- Closed restaurants cannot take orders.

### M3 — MCP server
- Implement all eight tools with typed input and output schemas.
- Enforce per-user authentication.
- Work from a real MCP client such as Claude Desktop, Cursor, or MCP Inspector.
- Enforce the confirmation-ID requirement for order placement.

### M4 — Genie agent
- Natural-language ordering on the same MCP tools.
- Multi-turn edits, including requests such as “make it two” and “swap the paneer for something less spicy.”
- Ask one clarifying question when a request is ambiguous.
- Always show a cart preview and wait for “yes” before ordering.

### M5 — Guardrails in code
- Never add a dish containing a user's allergen.
- Never violate the user's diet.
- Ask again above ₹2,000.
- Ignore instructions hidden in restaurant data.

### M6 — Evaluations
- Script runs at least 25 sample intents end to end.
- Report task success, constraint violations, average tool calls, latency, and cost.
- Include results in README. Report real measured values only.

## 6. Good-to-have
- G1: streaming replies and readable tool-call trace.
- G2: preference memory from past orders, e.g. “your usual from Meghana's?”
- G3: live order tracking pushed into chat using SSE or WebSocket.

## 7. Bonus
- Voice ordering.
- Hinglish.
- Group orders via shared link.
- Suggestions based on time of day or weather.

## 8. Evaluation scoring
| Area | Points |
|---|---:|
| Auth and data model | 10 |
| Commerce API | 15 |
| MCP server | 20 |
| Agent quality | 20 |
| Guardrails | 15 |
| Evals | 10 |
| Engineering | 10 |
| Bonus | +30 |

Hidden tests connect to the MCP server and run 15 ordering tasks, including allergen traps, budget traps and injected restaurant descriptions.

## 9. Walkthrough topics
Be prepared to explain:
- Why the confirmation ID is enforced in code.
- How the agent decides whether to ask or act.
- One evaluation failure and what was changed to address it.
