# MCP Server Specification

## 1. Implementation
Use FastMCP (recommended) with the official MCP Python ecosystem. Verify the APIs against the installed version.

- Remote endpoint: `/mcp`
- Transport: Streamable HTTP
- Authentication: bearer token per user
- Execution model: Asynchronous-first — define MCP tool handlers with `async def`, use `httpx.AsyncClient` for Commerce API requests or `AsyncSession` for shared async service calls, and avoid any blocking I/O inside tool handlers.
- All eight tool names below are mandatory and must remain exact.

## 2. Required tools

### `search_restaurants`
Search restaurants using relevant filters such as city, cuisine, rating, budget and ETA. Return restaurant identifiers and useful structured fields.

### `get_menu`
Input includes `restaurant_id`. Return the restaurant's dishes and structured attributes needed for filtering: IDs, names, veg type, Jain suitability, spice level, allergens, price, prep time and rating.

### `add_to_cart`
Add a dish and quantity to the authenticated user's cart. Validate that the dish exists and is eligible for the user. Never trust a client-supplied user ID.

### `view_cart`
Return the authenticated user's cart, item quantities, current prices/subtotal and any relevant warnings.

### `preview_order`
Revalidate cart contents and constraints; calculate total; return a confirmation ID and expiry. Bind the confirmation to the authenticated user and the exact cart state.

### `place_order`
Requires the confirmation ID returned by `preview_order`. Reject if missing, invalid, expired, already used, belongs to another user, or no longer matches the cart. Revalidate all constraints and place the order atomically.

### `track_order`
Return the authenticated user's order status and relevant tracking details. Verify ownership.

### `cancel_order`
Cancel an eligible order belonging to the authenticated user. Define allowed cancellation states and test them.

## 3. Authentication
- Parse bearer token from the HTTP Authorization header.
- Validate signature/expiry or look up an opaque token securely.
- Resolve the authenticated principal on the server.
- Pass the principal context to tool handlers.
- Do not accept identity from ordinary tool arguments.
- Return an authentication error for missing/invalid tokens.
- Ensure internal Commerce API calls are also authenticated or otherwise protected from public access.

## 4. Tool schema requirements
- Use typed inputs and outputs.
- Add descriptions that explain required identifiers and constraints.
- Use enums/literals for constrained values.
- Return structured content where supported.
- Keep tool functions thin and delegate to services/API clients.

## 5. Confirmation protocol
1. `preview_order` validates the current cart.
2. Backend creates a cryptographically unpredictable confirmation ID.
3. Record owner, cart identity/version or fingerprint, total snapshot and expiry.
4. Agent displays preview and asks the user to approve.
5. Only after an explicit affirmative response, call `place_order`.
6. Backend atomically verifies and consumes the confirmation.
7. A changed cart requires a new preview and confirmation.
8. A confirmation is single-use and user-bound.

The LLM must not create or invent confirmation IDs.

## 6. Testing
- Use `pytest-asyncio` and an async MCP client (`httpx.AsyncClient` / async MCP `ClientSession`) for all tool and transport tests.
- Test each tool's happy path and invalid inputs asynchronously.
- Test missing/invalid bearer token.
- Test cross-user cart/order access.
- Test all eight tools from MCP Inspector or another real MCP client.
- Test confirmation expiry, replay, wrong-user and changed-cart cases.
- Test the exact `/mcp` path and Streamable HTTP transport.
