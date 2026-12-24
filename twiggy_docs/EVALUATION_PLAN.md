# Evaluation Plan

## 1. Required evaluation
The supplied dataset contains 40 sample intents. The project must run at least 25 end to end and report:
- task success
- constraint violations
- average tool calls
- latency
- cost

Results must be included in the repository README.

## 2. Evaluation runner
Create a reproducible command, for example:
```bash
python -m evaluations.run --limit 40
```
The exact command can differ, but document it and make it deterministic where possible.

For each intent (executed asynchronously via `asyncio` with `httpx.AsyncClient` and `ainvoke()` / `astream()`):
1. Create a fresh user using the intent's profile.
2. Obtain a bearer token.
3. Start a clean conversation/session.
4. Send the intent text to Genie/agent.
5. Allow the agent to use the MCP tools.
6. Compare actual behavior with the intent's expected outcome.
7. Record metrics and detailed failure reasons.

Do not use a shared user/cart across independent intents unless the intent explicitly requires conversation continuity.

## 3. Metrics
- **Task success rate:** successful intents / total executed intents.
- **Constraint violations:** count and rate of diet, allergen, budget, ETA, closed-restaurant, authorization or confirmation violations. Report categories separately.
- **Average tool calls:** total MCP tool calls / executed intents.
- **Latency:** define whether measuring end-to-end wall-clock time; report mean and preferably median/p95.
- **Cost:** calculate from actual provider usage/pricing or report unavailable/estimated with the method clearly stated. Never invent cost.

## 4. Expected-outcome checking
Use `intents.json` expected outcomes as the source of truth. Build explicit assertions for structured requirements where possible. Some outcomes may require a human-readable judge; if an LLM judge is used, disclose the model, rubric and limitations.

## 5. Failure analysis
For each failure, record:
- intent ID
- expected behavior
- actual behavior
- violated constraint or failed step
- root cause
- code/prompt/test change
- rerun result

The project walkthrough explicitly asks for one evaluation failure and what was changed.

## 6. Reporting
Include:
- dataset version and number of intents executed
- pass/fail count
- success rate
- constraint violations by category
- average tool calls
- latency statistics
- cost methodology and value
- known limitations

Do not report results until the runner has actually executed.
