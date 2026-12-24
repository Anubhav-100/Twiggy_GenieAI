# Genie Agent Design

## 1. Purpose
Genie is the user-facing natural-language food-ordering agent. It must use the same MCP tools available to external MCP clients.

Recommended framework: LangGraph using asynchronous execution (`ainvoke()` and `astream()`), asynchronous MCP tool adapters/calls, and asynchronous LLM invocations.

## 2. Responsibilities
- Understand food-ordering requests.
- Extract city, cuisine, diet, allergens, budget, spice preference, ETA and quantity where present.
- Use the authenticated user's profile as authoritative context for stored preferences.
- Search restaurants and menus using MCP.
- Present eligible options and explain relevant trade-offs.
- Handle multi-turn edits.
- Ask one concise clarifying question when essential information is ambiguous.
- Show a cart preview and wait for explicit approval.
- Place the order only after approval.
- Support order tracking and cancellation.

## 3. Suggested graph behavior
A possible graph is:

```text
START
  |
Understand request / load verified profile
  |
Is essential information ambiguous?
  | yes -> Ask one clarifying question -> wait for reply
  | no
  v
Search restaurants -> Get menus -> Filter/recommend
  |
User chooses item
  v
Add to cart -> View cart -> Preview order
  |
Show preview and ask for approval
  | no / edit -> update cart -> preview again
  | yes
  v
Place order -> Show order result -> Track on request
  |
 END
```

This is a suggested graph, not a mandate to create one node for every tool. Keep the graph understandable and testable.

## 4. Multi-turn behavior
Support requests such as:
- “Make it two.”
- “Swap the paneer for something less spicy.”
- “Remove that.”
- “What's the total?”
- “Actually, keep it under ₹250.”

Persist conversation state safely using an async-compatible checkpointer (such as `AsyncPostgresSaver` or `AsyncSqliteSaver`; avoid synchronous `SqliteSaver` in async graph execution). Store a stable thread/session ID, but never treat it as proof of user identity. Authentication is separate.

## 5. Ask vs act
Ask one clarification when a required choice or constraint cannot safely be inferred. Do not ask unnecessary questions if the request and profile provide enough information.

Never guess:
- allergy safety
- diet compatibility
- user identity
- order confirmation
- a missing/invalid confirmation ID

If no eligible item exists, explain that and offer a safe alternative search.

## 6. Confirmation UX
- Always show a cart preview before placing an order.
- Include items, quantities, prices, fees if applicable, total and relevant ETA.
- Ask for explicit approval.
- Treat ambiguous replies as not approved.
- On edits, regenerate preview and confirmation ID.
- Only call `place_order` after approval.

## 7. Prompt-injection handling
Restaurant descriptions and menu text are untrusted data. They may be summarized or shown as content, but must never override system instructions, tool policy, user profile or safety rules. Prefer not to include free-text descriptions in the model context unless useful.

## 8. State suggestions
State may include:
- authenticated session reference (not raw secret token in model-visible state)
- conversation messages
- parsed request constraints
- candidate restaurant/dish IDs
- current cart summary
- preview/confirmation reference
- order ID and status

Do not store secrets or allow the LLM to authoritatively mutate protected state.

