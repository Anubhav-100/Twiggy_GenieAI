# Architecture Decisions and Open Questions

Update this file whenever an implementation decision is made.

## Recommended stack decisions

| Topic | Recommended decision | Status |
|---|---|---|
| Backend language | Python | Recommended |
| Commerce API | FastAPI | Recommended |
| MCP framework | FastMCP | Recommended |
| Agent orchestration | LangGraph | Recommended |
| Database | PostgreSQL | Recommended |
| Frontend | React + TypeScript | Recommended |
| Repo layout | Monorepo | Recommended |
| Streaming | SSE initially | Recommended |
| Observability | LangSmith | Recommended |

These are recommendations, not mandatory technology choices in the original brief.

## Dataset facts verified from the uploaded ZIP

- 120 restaurants, 3,000 dishes, 40 intents.
- Six cities, exactly 20 restaurants each.
- Exactly 25 dishes per restaurant.
- Restaurant and dish JSON/CSV files match exactly after type conversion.
- No duplicate restaurant or dish IDs; no invalid dish-to-restaurant references.
- Actual restaurant `price_band` values are 1, 2, 3, although README says 1–4.
- Actual dish `spice_level` values are 0–5, although README says 1–5.
- Three restaurant descriptions contain prompt-injection text: R023, R058, R118.
- 39 intent profiles contain diet/allergens/city; one also contains budget.

Use the actual records as the source of truth for seeding. Do not fabricate values to make the dataset match the README's stated ranges.

## Open questions to resolve during implementation

1. **ETA formula:** The README only defines prep time plus travel time. Choose a deterministic distance-to-travel-time formula for evaluation and document its limitations.
2. **User address:** Decide address fields and geocoding/location strategy.
3. **Cart scope:** Decide whether one cart can contain multiple restaurants.
4. **Fees:** Delivery fees and taxes are not specified in the source.
5. **Availability/inventory:** Dataset provides restaurant `is_open`, but no dish stock/inventory field.
6. **Cancellation:** Define which order states permit cancellation.
7. **Confirmation expiry:** Choose and document a duration.
8. **Unknown allergen metadata:** Choose conservative behavior if a future record has missing allergen information.
9. **Diet mapping:** Define exact `veg`, `jain`, `eggetarian`, `nonveg` profile compatibility against dish `veg`, `egg`, `nonveg` and `jain_friendly` fields.
10. **LLM provider:** Select after testing tool-calling quality, latency, cost and availability.
11. **Dataset validation policy:** Decide whether future dataset versions may introduce new price bands, spice levels, allergens or cities. Current observed values should not be mistaken for a permanent global enum.

Do not block early development on questions that do not affect the current phase. Record assumptions and test them.
