# Development Phases and Acceptance Criteria

Build sequentially. Do not begin the next phase until the current phase's acceptance criteria pass, unless the user explicitly approves parallel work.

## Phase 0 — Repository reconnaissance and plan
Tasks:
- Inspect existing files and repository state.
- Read all project docs.
- Identify environment and installed tool versions.
- Create a concise implementation plan and list uncertainties.

Exit criteria:
- No existing work overwritten.
- Repository structure and immediate next task agreed.

## Phase 1 — Dataset and project foundation
Tasks:
- Download the dataset ZIP from the URL in `DATASET_GUIDE.md`.
- Inspect archive contents and README.
- Validate JSON/CSV row counts and fields.
- Inspect all 40 intents and their expected outcomes.
- Initialize project, Python environment, frontend package and Git.
- Add `.gitignore` and `.env.example`.

Exit criteria:
- Dataset files present locally but not committed if licensing/size policy says otherwise.
- Validation report confirms actual counts and schema.
- Original IDs preserved.
- Project starts with documented commands.

## Phase 2 — Database and Commerce API
Tasks:
- Implement SQLAlchemy models and migrations.
- Seed restaurants and dishes idempotently.
- Implement signup/login/profile.
- Implement exact `POST /api/eval/token`.
- Implement restaurant search, menus, carts and order operations.
- Implement order lifecycle simulator.
- Implement ETA calculation and document formula.
- Add service and API tests.

Exit criteria:
- Database seeds successfully.
- Required IDs can be retrieved.
- Core API works without LLM/MCP.
- Evaluation-token endpoint returns a usable token.
- Closed restaurant and user isolation tests pass.

## Phase 3 — MCP server
Tasks:
- Build FastMCP remote server.
- Expose exactly the eight required tool names.
- Add typed input/output schemas.
- Add bearer authentication and per-user context.
- Connect tools to Commerce API/services.
- Enforce confirmation flow.
- Test through MCP Inspector or another real MCP client.

Exit criteria:
- `/mcp` uses Streamable HTTP.
- All tools work with valid token.
- Missing/invalid token rejected.
- Cross-user access rejected.
- Confirmation negative tests pass.
- External MCP client test recorded.

## Phase 4 — LangGraph agent
Tasks:
- Define typed state and graph flow.
- Connect to MCP tools through an MCP client adapter.
- Implement intent extraction and constraint handling.
- Implement restaurant/menu search and recommendation.
- Implement multi-turn edits.
- Implement clarification behavior.
- Implement preview-and-confirm workflow.
- Add agent integration tests.

Exit criteria:
- Agent can complete a normal order flow.
- “Make it two” and item-swap edits work.
- Ambiguous request asks one useful clarification.
- Agent always previews and waits for explicit yes.
- Agent cannot bypass MCP/backend guardrails.

## Phase 5 — Security and guardrails hardening
Tasks:
- Centralize diet/allergen eligibility logic.
- Enforce budget and ₹2,000 re-confirmation.
- Test prompt-injection data.
- Harden confirmation expiry, replay and cart binding.
- Revalidate at preview and placement.
- Review logs, secrets and error messages.

Exit criteria:
- Security tests in `GUARDRAILS_SECURITY.md` pass.
- No critical constraint violation in the tested scenarios.

## Phase 6 — Genie frontend
Tasks:
- Build React chat interface.
- Add streaming response display.
- Show readable tool-call trace.
- Add live cart panel.
- Add preview and explicit confirmation controls.
- Add order status/tracking display.
- Handle errors and loading states.

Exit criteria:
- Full flow works through browser UI.
- Cart view remains consistent with backend.
- User cannot accidentally place an order without confirmation.

## Phase 7 — Evals and quality
Tasks:
- Implement runner for at least 25 intents; target all 40.
- Capture required metrics.
- Add regression tests for every discovered failure.
- Fix failures and rerun.
- Publish actual results in README.

Exit criteria:
- Reproducible evaluation command.
- Results and methodology documented.
- No fabricated metrics.

## Phase 8 — Deployment and documentation
Tasks:
- Dockerize services.
- Configure production database and secrets.
- Deploy API, MCP server and frontend.
- Verify remote `/mcp` connectivity and bearer auth.
- Document test-token creation and MCP client configuration.
- Write architecture and operational instructions.

Exit criteria:
- Deployed system works end to end.
- README and ARCHITECTURE.md are current.
- Public repository meets brief's creation/public visibility requirements.
- Final smoke tests pass.

## Build discipline
At the end of every phase, update `PROGRESS.md`. Do not mark a phase complete based only on code generation; run its acceptance tests.
