# Commerce API Contracts

The brief mandates the evaluation-token endpoint and commerce capabilities, but does not prescribe every route path or payload. The paths below are proposed; preserve the exact required evaluation route.

## 1. Required evaluation endpoint
### `POST /api/eval/token`
Request:
```json
{
  "profile": {
    "diet": "veg",
    "allergens": ["peanuts"],
    "city": "Delhi",
    "budget": 500
  }
}
```
Response:
```json
{"token": "opaque-or-signed-bearer-token"}
```
Requirements:
- Create a fresh user for each successful request.
- Validate diet against `veg | jain | eggetarian | nonveg`.
- Store the supplied profile.
- Token must authenticate to the MCP server.
- Do not return a user ID as a substitute for a token.
- Add tests for each supported diet and invalid payloads.

## 2. Suggested REST routes
These are implementation suggestions, not exact paths required by the brief.

| Method | Suggested path | Purpose |
|---|---|---|
| POST | `/api/auth/signup` | Register |
| POST | `/api/auth/login` | Log in |
| GET | `/api/me` | Current user/profile |
| PATCH | `/api/me/profile` | Update profile |
| GET | `/api/restaurants` | Search/filter restaurants |
| GET | `/api/restaurants/{restaurant_id}/menu` | Get menu |
| POST | `/api/cart/items` | Add dish |
| GET | `/api/cart` | View current cart |
| PATCH | `/api/cart/items/{item_id}` | Change quantity |
| DELETE | `/api/cart/items/{item_id}` | Remove item |
| POST | `/api/orders/preview` | Create preview/confirmation |
| POST | `/api/orders` | Place order |
| GET | `/api/orders/{order_id}` | Track order |
| POST | `/api/orders/{order_id}/cancel` | Cancel order |

## 3. Search behavior
Support filters required by the brief:
- city
- cuisine
- vegetarian/diet suitability
- price/budget
- rating
- delivery ETA

Use structured fields for eligibility. Do not infer allergy safety from descriptions.

## 4. Delivery ETA
Calculate:
`ETA = dish/restaurant preparation minutes + distance-based travel time`.

The source does not prescribe the travel-time formula. Document the chosen deterministic approximation and test it. Restaurant coordinates are in the dataset; user address needs a location representation or a documented geocoding strategy. Avoid pretending that an approximate formula is live traffic routing.

## 5. Order lifecycle
Simulator must drive:
`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`.

Closed restaurants cannot accept orders. Define and test cancellation transitions; the brief names cancellation but does not specify every allowed transition.

## 6. API behavior
- Use Pydantic request/response models.
- Return consistent error codes and machine-readable error bodies.
- Derive current user from verified bearer/session context.
- Enforce ownership in every cart/order operation.
- Use database transactions for state-changing operations.
- Revalidate safety and price constraints at preview and placement.
