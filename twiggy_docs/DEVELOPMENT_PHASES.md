# Development Phases and Task-by-Task Implementation

## Core Development Rules

The project must be developed incrementally, feature by feature.

**Never implement an entire phase in one operation.**

Follow these mandatory rules throughout development:

1. Work on only ONE development task at a time.
2. Do not combine multiple endpoints or features into a single task.
3. Before implementation, inspect the existing code and understand its dependencies.
4. Modify only the files necessary for the current task.
5. Do not rewrite existing working code unnecessarily.
6. Write appropriate tests for every feature immediately after implementing it.
7. Run tests and verify the actual output before marking a task complete.
8. Explain the implementation, including modified files and important code decisions.
9. Update `PROGRESS.md` after completing each task.
10. Wait for explicit user approval before starting the next task.

If a task reveals a problem in an earlier feature, fix that problem before proceeding.

Do not implement future features, introduce unnecessary abstractions, or perform unrelated refactoring.

### Mandatory Task Completion Report

After every task, provide:

- **Task:** What feature was implemented?
- **Files Created:** Newly created files.
- **Files Modified:** Existing files changed.
- **Implementation:** Brief explanation of how it works.
- **Testing:** Tests performed and their actual results.
- **Issues:** Any remaining problems or limitations.
- **Next Task:** The next task in the development sequence.

Stop after providing this report. Wait for user approval.

---

# Phase 1 — Commerce Backend API Development

Develop the complete Twiggy Commerce Backend API before starting MCP development.

## 1. Project Foundation

1.1. Inspect the existing repository and project structure.

1.2. Read the project brief and dataset documentation.

1.3. Create the backend project structure.

1.4. Configure the Python virtual environment.

1.5. Install required backend dependencies (including async DB drivers `asyncpg`, `aiosqlite`, `greenlet`, and `pytest-asyncio`).

1.6. Configure environment variables and `.env.example`.

1.7. Configure `.gitignore`.

1.8. Create the FastAPI application entry point.

1.9. Implement a basic health-check endpoint.

1.10. Test the application startup and health-check endpoint.

## 2. Database Development

2.1. Configure the asynchronous database connection (`postgresql+asyncpg://`, with optional `sqlite+aiosqlite://` for local dev/testing) using `create_async_engine()`.

2.2. Implement asynchronous database session management (`async_sessionmaker`, `AsyncSession`, `async with` lifecycle, and FastAPI async `get_db` dependency).

2.3. Configure SQLAlchemy 2.0 async declarative base and connection-pooling/cleanup settings.

2.4. Initialize database migrations using Alembic configured for SQLAlchemy async engines (`async_engine_from_config` / `run_sync`).

2.5. Create the User database model.

2.6. Create the Restaurant database model.

2.7. Create the Dish database model.

2.8. Create the Cart database model.

2.9. Create the CartItem database model.

2.10. Create the Order database model.

2.11. Create the OrderItem database model.

2.12. Define relationships and foreign keys.

2.13. Generate and apply database migrations.

2.14. Test asynchronous database connectivity (`await session.execute()`) and model relationships using `pytest-asyncio`.

## 3. Dataset Integration

3.1. Download the dataset ZIP from `DATASET_GUIDE.md`.

3.2. Inspect the archive contents.

3.3. Read the dataset README.

3.4. Validate restaurant JSON and CSV files.

3.5. Validate dish JSON and CSV files.

3.6. Validate the original restaurant and dish IDs.

3.7. Implement asynchronous restaurant dataset loading using `AsyncSession`.

3.8. Test asynchronous restaurant dataset loading.

3.9. Implement asynchronous dish dataset loading using `AsyncSession`.

3.10. Test asynchronous dish dataset loading.

3.11. Verify restaurant and dish relationships.

3.12. Verify total record counts and required fields.

3.13. Implement idempotent asynchronous database seeding using `AsyncSession`.

3.14. Test repeated asynchronous database seeding.

## 4. Authentication Development

4.1. Implement password hashing utilities.

4.2. Implement JWT token generation.

4.3. Implement JWT token validation.

4.4. Implement the `async def` user signup endpoint using `AsyncSession`.

4.5. Test successful signup asynchronously using `pytest-asyncio` and `httpx.AsyncClient`.

4.6. Test duplicate email registration.

4.7. Test invalid signup data.

4.8. Implement the `async def` user login endpoint using `AsyncSession`.

4.9. Test successful login asynchronously using `pytest-asyncio` and `httpx.AsyncClient`.

4.10. Test incorrect credentials.

4.11. Implement the asynchronous authenticated-user dependency.

4.12. Test protected endpoint access asynchronously.

## 5. User Profile Development

5.1. Implement the `async def` get-user-profile endpoint using `AsyncSession`.

5.2. Test profile retrieval asynchronously.

5.3. Implement the `async def` update-user-profile endpoint using `AsyncSession`.

5.4. Test profile updates asynchronously.

5.5. Implement address management.

5.6. Implement diet preference management.

5.7. Implement allergen preference management.

5.8. Implement default budget management.

5.9. Test user profile isolation.

## 6. Evaluation Token Development

6.1. Implement `async def` `POST /api/eval/token` using `AsyncSession`.

6.2. Accept the required evaluation profile fields:
- diet
- allergens
- city
- budget

6.3. Create a fresh user for each evaluation-token request.

6.4. Generate a usable bearer token.

6.5. Return the exact required response structure.

6.6. Test the endpoint asynchronously (`pytest-asyncio` + `httpx.AsyncClient`) against the project's required contract.

6.7. Verify that the returned token works with authenticated endpoints.

## 7. Restaurant API Development

7.1. Implement the `async def` restaurant listing endpoint using `AsyncSession`.

7.2. Test restaurant listing.

7.3. Implement `async def` restaurant detail retrieval using `AsyncSession`.

7.4. Test restaurant detail retrieval.

7.5. Implement cuisine filtering.

7.6. Test cuisine filtering.

7.7. Implement city filtering.

7.8. Test city filtering.

7.9. Implement restaurant rating filtering.

7.10. Test rating filtering.

7.11. Implement restaurant availability filtering.

7.12. Test closed-restaurant handling.

7.13. Implement restaurant search.

7.14. Test restaurant search.

## 8. Menu API Development

8.1. Implement `async def` menu retrieval for a restaurant using `AsyncSession`.

8.2. Test menu retrieval asynchronously.

8.3. Implement `async def` dish detail retrieval using `AsyncSession`.

8.4. Test dish detail retrieval.

8.5. Implement vegetarian and non-vegetarian filtering.

8.6. Implement Jain-friendly filtering.

8.7. Implement spice-level filtering.

8.8. Implement price filtering.

8.9. Implement dish rating filtering.

8.10. Implement allergen eligibility filtering.

8.11. Test menu filtering and original dataset ID preservation.

## 9. Cart API Development

9.1. Implement `async def` cart creation or retrieval for the authenticated user using `AsyncSession`.

9.2. Test cart creation and retrieval asynchronously.

9.3. Implement `async def` add-item-to-cart endpoint.

9.4. Test adding a dish to the cart asynchronously.

9.5. Implement `async def` update-cart-item-quantity endpoint.

9.6. Test quantity updates asynchronously.

9.7. Implement `async def` remove-cart-item endpoint.

9.8. Test item removal asynchronously.

9.9. Implement `async def` clear-cart endpoint.

9.10. Test cart clearing.

9.11. Implement cart total calculation.

9.12. Test cart total calculation.

9.13. Implement cart ownership validation.

9.14. Test cross-user cart isolation.

## 10. Delivery ETA Development

10.1. Implement distance calculation between restaurant and user address.

10.2. Implement distance-based travel-time calculation.

10.3. Implement delivery ETA calculation.

10.4. Include dish preparation time in ETA.

10.5. Test ETA calculations using different restaurant locations.

10.6. Document the ETA calculation formula and assumptions.

## 11. Order API Development

11.1. Implement `async def` order creation from a cart using async transactions.

11.2. Test order creation asynchronously.

11.3. Implement `async def` order detail retrieval using `AsyncSession`.

11.4. Test order detail retrieval asynchronously.

11.5. Implement `async def` user order history using `AsyncSession`.

11.6. Test order history asynchronously.

11.7. Implement `async def` order cancellation using `AsyncSession`.

11.8. Test order cancellation rules.

11.9. Implement order ownership validation.

11.10. Test cross-user order isolation.

11.11. Prevent ordering from closed restaurants.

11.12. Test closed-restaurant order rejection.

## 12. Order Lifecycle Simulator

12.1. Define order status values.

12.2. Implement the PLACED status.

12.3. Implement the ACCEPTED transition.

12.4. Implement the PREPARING transition.

12.5. Implement the OUT_FOR_DELIVERY transition.

12.6. Implement the DELIVERED transition.

12.7. Implement automatic lifecycle simulation.

12.8. Test valid status transitions.

12.9. Test invalid status transitions.

12.10. Test order tracking through the complete lifecycle.

### Phase 1 Completion Criteria

- All required database models and relationships work.
- Dataset contains the original 120 restaurants and 3,000 dishes.
- Authentication and profile management work.
- Evaluation-token endpoint follows the exact contract.
- Restaurant, menu, cart and order APIs work.
- ETA calculation works and is documented.
- Order lifecycle simulator works.
- All implemented endpoints have appropriate tests.
- API works independently without an LLM or MCP server.

---

# Phase 2 — MCP Server Development

Develop the MCP server using the completed Commerce Backend API.

## 1. MCP Server Foundation

1.1. Create the MCP server module.

1.2. Install the required MCP SDK.

1.3. Initialize the FastMCP server with async-first execution.

1.4. Configure the Streamable HTTP transport.

1.5. Configure the `/mcp` endpoint.

1.6. Implement async server startup and lifespan resource cleanup.

1.7. Test MCP server connectivity asynchronously.

## 2. Authentication and User Context

2.1. Implement bearer-token extraction.

2.2. Implement bearer-token validation.

2.3. Implement authenticated user identification.

2.4. Establish per-user request context.

2.5. Test valid bearer-token authentication.

2.6. Test missing bearer-token rejection.

2.7. Test invalid bearer-token rejection.

2.8. Test cross-user data isolation.

## 3. MCP Tool Development

Implement each tool independently. Every tool must have its own implementation and testing task.

### Tool 1 — `search_restaurants`

3.1. Define the tool input schema.

3.2. Implement the `async def` `search_restaurants` tool without blocking the event loop.

3.3. Connect it to the Commerce API via `httpx.AsyncClient` (or shared async service with `AsyncSession`).

3.4. Define the tool output schema.

3.5. Test the tool asynchronously through an MCP client.

### Tool 2 — `get_menu`

3.6. Define the tool input schema.

3.7. Implement the `async def` `get_menu` tool without blocking the event loop.

3.8. Connect it to the Commerce API via `httpx.AsyncClient` (or shared async service with `AsyncSession`).

3.9. Define the tool output schema.

3.10. Test the tool asynchronously through an MCP client.

### Tool 3 — `add_to_cart`

3.11. Define the tool input schema.

3.12. Implement the `async def` `add_to_cart` tool without blocking the event loop.

3.13. Connect it to the Commerce API via `httpx.AsyncClient` (or shared async service with `AsyncSession`).

3.14. Define the tool output schema.

3.15. Test the tool asynchronously through an MCP client.

### Tool 4 — `view_cart`

3.16. Define the tool input schema.

3.17. Implement the `async def` `view_cart` tool without blocking the event loop.

3.18. Connect it to the Commerce API via `httpx.AsyncClient` (or shared async service with `AsyncSession`).

3.19. Define the tool output schema.

3.20. Test the tool asynchronously through an MCP client.

### Tool 5 — `preview_order`

3.21. Define the tool input schema.

3.22. Implement the `async def` `preview_order` tool using async DB/HTTP operations.

3.23. Validate the current cart and user constraints.

3.24. Generate a unique confirmation ID.

3.25. Implement confirmation expiry.

3.26. Bind the confirmation ID to the user and cart.

3.27. Define the tool output schema.

3.28. Test the preview and confirmation generation.

### Tool 6 — `place_order`

3.29. Define the tool input schema.

3.30. Implement the `async def` `place_order` tool using async DB/HTTP operations.

3.31. Validate the confirmation ID.

3.32. Validate confirmation ownership and expiry.

3.33. Prevent confirmation replay.

3.34. Revalidate the cart before order placement.

3.35. Define the tool output schema.

3.36. Test valid order placement.

3.37. Test invalid and expired confirmation IDs.

3.38. Test order placement without confirmation.

### Tool 7 — `track_order`

3.39. Define the tool input schema.

3.40. Implement the `async def` `track_order` tool without blocking the event loop.

3.41. Connect it to the Commerce API via `httpx.AsyncClient` (or shared async service with `AsyncSession`).

3.42. Define the tool output schema.

3.43. Test order tracking asynchronously through an MCP client.

### Tool 8 — `cancel_order`

3.44. Define the tool input schema.

3.45. Implement the `async def` `cancel_order` tool without blocking the event loop.

3.46. Connect it to the Commerce API via `httpx.AsyncClient` (or shared async service with `AsyncSession`).

3.47. Define the tool output schema.

3.48. Test order cancellation asynchronously through an MCP client.

## 4. MCP Integration and Verification

4.1. Verify that exactly the eight required tools are exposed.

4.2. Verify all tool input and output schemas.

4.3. Test all tools using MCP Inspector.

4.4. Test authentication through a real MCP client.

4.5. Test user isolation across different tokens.

4.6. Test confirmation security.

4.7. Verify Streamable HTTP connectivity.

4.8. Document MCP connection instructions.

### Phase 2 Completion Criteria

- MCP server works over Streamable HTTP at `/mcp`.
- Exactly eight required tools are exposed.
- All tools work with valid bearer authentication.
- Invalid and missing tokens are rejected.
- User isolation works.
- Confirmation security is enforced in backend code.
- External MCP client testing is successful.

---

# Phase 3 — Agent Development

Develop Genie using LangGraph and the existing MCP tools.

## 1. Agent Foundation

1.1. Create the agent module.

1.2. Install required LangGraph and LLM dependencies.

1.3. Configure the LLM provider.

1.4. Configure environment variables for the LLM.

1.5. Initialize the LangGraph workflow for asynchronous execution (`ainvoke()` and `astream()`).

1.6. Test basic asynchronous LLM connectivity.

## 2. MCP Client Integration

2.1. Initialize the asynchronous MCP client.

2.2. Connect the agent to the remote MCP server asynchronously.

2.3. Authenticate using the user's bearer token.

2.4. Retrieve available MCP tools asynchronously.

2.5. Test individual asynchronous tool invocation.

2.6. Verify MCP tool errors are handled correctly.

## 3. Agent State and Workflow

3.1. Define the agent's typed state.

3.2. Define conversation message handling.

3.3. Implement the asynchronous initial agent node (using async LLM calls).

3.4. Implement the asynchronous tool execution node.

3.5. Implement conditional tool routing.

3.6. Connect graph nodes and edges.

3.7. Compile the graph with an async-compatible checkpointer.

3.8. Test the basic agent workflow asynchronously with `ainvoke()` and `astream()`.

## 4. Intent and Constraint Extraction

4.1. Implement user intent extraction.

4.2. Implement restaurant preference extraction.

4.3. Implement cuisine extraction.

4.4. Implement budget extraction.

4.5. Implement delivery-time extraction.

4.6. Implement diet preference extraction.

4.7. Implement allergen extraction.

4.8. Implement spice-level extraction.

4.9. Test constraint extraction using sample intents.

## 5. Restaurant Recommendation

5.1. Implement restaurant search through MCP.

5.2. Implement restaurant result interpretation.

5.3. Implement constraint-aware restaurant selection.

5.4. Implement menu retrieval through MCP.

5.5. Implement dish eligibility verification.

5.6. Implement dish recommendation.

5.7. Test recommendations against user constraints.

## 6. Cart Management

6.1. Implement add-to-cart tool invocation.

6.2. Implement cart retrieval.

6.3. Implement quantity modification.

6.4. Implement item replacement.

6.5. Implement cart total interpretation.

6.6. Test multi-turn cart modifications.

## 7. Conversation Management

7.1. Implement conversation history management.

7.2. Implement conversation memory using thread IDs with an async-compatible checkpointer (`AsyncPostgresSaver` or `AsyncSqliteSaver`).

7.3. Implement follow-up message handling.

7.4. Implement contextual reference resolution.

7.5. Handle requests such as "make it two".

7.6. Handle requests such as "replace the paneer with something less spicy".

7.7. Test multi-turn conversations.

## 8. Clarification and Confirmation

8.1. Implement ambiguity detection.

8.2. Implement one-question clarification behavior.

8.3. Implement clarification response handling.

8.4. Implement order preview generation.

8.5. Display cart details before ordering.

8.6. Implement explicit user confirmation handling.

8.7. Invoke `place_order` only after valid confirmation.

8.8. Handle negative confirmation.

8.9. Test the complete ordering workflow.

## 9. Agent Guardrails

9.1. Enforce diet restrictions.

9.2. Enforce allergen restrictions.

9.3. Enforce budget restrictions.

9.4. Implement the ₹2,000 re-confirmation rule.

9.5. Prevent prompt injection from restaurant and dish descriptions.

9.6. Prevent unauthorized tool execution.

9.7. Test guardrails against adversarial inputs.

### Phase 3 Completion Criteria

- Agent connects to the remote MCP server.
- All eight tools are usable through the agent.
- Natural-language ordering works.
- Multi-turn modifications work.
- Ambiguous requests trigger appropriate clarification.
- The agent always previews the cart.
- Explicit confirmation is required before ordering.
- Backend guardrails cannot be bypassed through the agent.

---

# Phase 4 — Frontend Development

Develop the Genie web application using React.

## 1. Frontend Foundation

1.1. Initialize the React frontend project.

1.2. Configure the frontend package manager.

1.3. Install required frontend dependencies.

1.4. Configure environment variables.

1.5. Establish the frontend folder structure.

1.6. Implement the main application layout.

1.7. Test frontend startup.

## 2. Chat Interface

2.1. Create the chat page.

2.2. Implement the chat message component.

2.3. Implement the user message display.

2.4. Implement the assistant message display.

2.5. Implement the message input field.

2.6. Implement the send-message functionality.

2.7. Implement loading indicators.

2.8. Test basic chat interactions.

## 3. Backend Integration

3.1. Configure asynchronous backend API connectivity (`fetch` / `async`/`await`).

3.2. Implement user authentication integration.

3.3. Implement asynchronous chat request handling.

3.4. Connect the frontend to the agent.

3.5. Implement streaming response handling (SSE / `ReadableStream`).

3.6. Test end-to-end chat communication.

## 4. Tool Visualization

4.1. Implement asynchronous tool-call event handling from streamed responses.

4.2. Create the tool-call display component.

4.3. Display tool names and execution status.

4.4. Display tool results in a readable format.

4.5. Handle tool execution errors.

4.6. Test tool-call visualization.

## 5. Cart Interface

5.1. Create the cart panel.

5.2. Display cart items.

5.3. Display item quantities.

5.4. Display individual item prices.

5.5. Display the cart total.

5.6. Implement cart refresh functionality.

5.7. Test cart synchronization with the backend.

## 6. Order Preview and Confirmation

6.1. Create the order preview component.

6.2. Display restaurant and dish details.

6.3. Display order total and delivery ETA.

6.4. Create the explicit confirmation button.

6.5. Implement confirmation request handling.

6.6. Implement order placement response handling.

6.7. Test the confirmation workflow.

## 7. Order Tracking

7.1. Create the order status component.

7.2. Display the current order status.

7.3. Implement asynchronous order tracking requests.

7.4. Implement automatic asynchronous status refresh.

7.5. Test order tracking.

## 8. Frontend Integration and Polish

8.1. Implement global error handling.

8.2. Implement empty states.

8.3. Implement responsive layouts.

8.4. Test the complete ordering workflow through the browser.

### Phase 4 Completion Criteria

- Chat interface works.
- Frontend communicates with the agent.
- Streaming responses work.
- Tool calls are visible.
- Cart reflects backend data.
- Order preview and confirmation work.
- Order tracking works.
- No order can be placed accidentally without explicit confirmation.

---

# Phase 5 — Evaluation and Tests

This phase focuses on comprehensive testing, regression testing, security validation and measurable evaluation.

## 1. Backend Testing

1.1. Review existing backend tests and ensure async tests use `pytest-asyncio` and `httpx.AsyncClient`.

1.2. Test authentication and authorization.

1.3. Test database relationships.

1.4. Test restaurant search and filters.

1.5. Test menu filtering.

1.6. Test cart operations.

1.7. Test order operations.

1.8. Test ETA calculation.

1.9. Test order lifecycle.

1.10. Test user isolation.

## 2. MCP Testing

2.1. Test MCP server connectivity.

2.2. Test all eight MCP tools.

2.3. Test tool input validation.

2.4. Test tool output schemas.

2.5. Test bearer authentication.

2.6. Test user isolation.

2.7. Test confirmation ID validation.

2.8. Test confirmation expiration.

2.9. Test confirmation replay prevention.

## 3. Agent Testing

3.1. Test restaurant recommendation accuracy.

3.2. Test diet constraint handling.

3.3. Test allergen constraint handling.

3.4. Test budget constraint handling.

3.5. Test delivery-time constraints.

3.6. Test ambiguous requests.

3.7. Test clarification behavior.

3.8. Test multi-turn conversations.

3.9. Test cart modification requests.

3.10. Test order confirmation behavior.

3.11. Test prompt-injection resistance.

## 4. Frontend Testing

4.1. Test chat functionality.

4.2. Test streaming responses.

4.3. Test tool-call visualization.

4.4. Test cart synchronization.

4.5. Test order preview.

4.6. Test confirmation controls.

4.7. Test order tracking.

4.8. Test frontend error handling.

## 5. Security and Guardrail Testing

5.1. Test allergen violation scenarios.

5.2. Test diet violation scenarios.

5.3. Test budget violation scenarios.

5.4. Test ₹2,000 re-confirmation.

5.5. Test closed-restaurant ordering.

5.6. Test malicious restaurant descriptions.

5.7. Test malicious dish descriptions.

5.8. Test unauthorized user access.

5.9. Test order placement without confirmation.

5.10. Test expired and reused confirmation IDs.

## 6. Sample Intent Evaluation

6.1. Inspect all 40 sample intents.

6.2. Understand expected outcomes for each intent.

6.3. Implement the asynchronous evaluation runner (`asyncio` + `httpx.AsyncClient` + `ainvoke()`/`astream()`).

6.4. Implement sample intent loading.

6.5. Implement individual asynchronous intent execution.

6.6. Implement expected-outcome comparison.

6.7. Implement task success calculation.

6.8. Implement constraint violation calculation.

6.9. Implement average tool-call calculation.

6.10. Implement latency measurement.

6.11. Implement cost measurement.

6.12. Run the first 25 sample intents.

6.13. Analyze failed intents.

6.14. Fix identified issues.

6.15. Run regression tests.

6.16. Expand evaluation to all 40 intents.

6.17. Generate the final evaluation report.

## 7. Final Engineering and Delivery

7.1. Review the complete project structure.

7.2. Remove unused code and dependencies.

7.3. Review error handling and logging.

7.4. Verify environment configuration and secret management.

7.5. Prepare Docker configuration.

7.6. Test production builds.

7.7. Deploy the backend and MCP server.

7.8. Deploy the frontend.

7.9. Verify deployed MCP connectivity.

7.10. Verify the complete deployed ordering workflow.

7.11. Update README.md.

7.12. Create or update ARCHITECTURE.md.

7.13. Document setup and execution commands.

7.14. Document evaluation-token generation.

7.15. Document MCP client configuration.

7.16. Publish actual evaluation results.

7.17. Verify public GitHub repository requirements.

7.18. Perform final end-to-end smoke testing.

### Phase 5 Completion Criteria

- Backend, MCP, agent and frontend tests pass.
- Security and guardrail tests pass.
- At least 25 sample intents are evaluated.
- Target all 40 sample intents.
- Evaluation results are reproducible.
- Metrics are based on actual executions.
- Deployment works end to end.
- Documentation reflects the actual implementation.
- No fabricated test results or performance metrics.

---

# Final Development Discipline

## Strict One-Task-at-a-Time Rule

The development task sequence must be followed strictly.

For example:

**Correct approach:**

- Task 4.4: Implement user signup endpoint.
- Stop and report results.
- Wait for user approval.
- Task 4.5: Test successful signup.
- Stop and report results.
- Wait for user approval.
- Task 4.6: Test duplicate email registration.
- Continue in sequence.

**Incorrect approach:**

- Implement signup, login, profile management and JWT authentication together.
- Modify multiple unrelated modules.
- Implement an entire section without user review.
- Automatically move to the next task.

## Progress Tracking

Maintain `PROGRESS.md` with:

- Current phase.
- Current task.
- Completed tasks.
- Pending tasks.
- Test results.
- Known issues.
- Next task.

Use these statuses:

- `NOT_STARTED`
- `IN_PROGRESS`
- `COMPLETED`
- `BLOCKED`

Only mark a task `COMPLETED` after successful implementation and verification.

A phase can only be marked `COMPLETED` after all its tasks and phase acceptance criteria pass.

**Most Important Instruction:**

Antigravity must behave like a developer working under code review, not an autonomous developer trying to finish the entire project in one execution.

Implement one small feature, test it, explain it, update progress and wait for approval before proceeding to the next feature.

Do not sacrifice code quality, security or understandability for development speed.
