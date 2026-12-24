# Database Design — Dataset-Validated, Application Schema Proposed

## 1. Scope and evidence

The supplied dataset ZIP was inspected before preparing this design. It contains:
- 120 restaurants (`R001`–`R120`)
- 3,000 dishes (`D0001`–`D3000`), exactly 25 per restaurant
- 40 sample intents
- Matching JSON and CSV restaurant/dish data

The dataset validates the source fields below. The user, profile, cart, order and confirmation tables are **application design proposals**, because those entities are not supplied as records in the dataset.

## 2. Dataset-backed tables

### `restaurants`
| Column | Suggested type | Source / constraints |
|---|---|---|
| `id` | VARCHAR(4) PK | Preserve `R001`–`R120` exactly |
| `name` | TEXT NOT NULL | Source |
| `city` | TEXT NOT NULL | Six observed cities |
| `cuisine` | TEXT NOT NULL | Source |
| `description` | TEXT NOT NULL | Untrusted content; never execute as instructions |
| `lat` | DOUBLE PRECISION NOT NULL | Source numeric coordinate |
| `lng` | DOUBLE PRECISION NOT NULL | Source numeric coordinate |
| `rating` | NUMERIC NOT NULL | Source |
| `open_hours` | TEXT NOT NULL | Source string |
| `is_open` | BOOLEAN NOT NULL | Closed restaurants cannot accept orders |
| `price_band` | SMALLINT NOT NULL | Observed values are 1, 2, 3; README says 1–4 |

### `dishes`
| Column | Suggested type | Source / constraints |
|---|---|---|
| `id` | VARCHAR(5) PK | Preserve `D0001`–`D3000` exactly |
| `restaurant_id` | VARCHAR(4) FK | References `restaurants.id` |
| `name` | TEXT NOT NULL | Source |
| `veg_type` | TEXT NOT NULL | Observed: `veg`, `egg`, `nonveg` |
| `jain_friendly` | BOOLEAN NOT NULL | Source |
| `spice_level` | SMALLINT NOT NULL | Observed range 0–5; README says 1–5 |
| `allergens` | JSONB NOT NULL | Source JSON array; CSV uses semicolon-separated values |
| `price` | INTEGER NOT NULL | Rupees |
| `prep_minutes` | INTEGER NOT NULL | Source |
| `rating` | NUMERIC NOT NULL | Source |

Recommended indexes:
- `dishes(restaurant_id)`
- `restaurants(city, is_open)`
- `dishes(veg_type, price)`
- GIN index on `dishes.allergens` if PostgreSQL JSONB containment queries are used.

Use a check constraint for observed categorical values only after deciding whether the application must accept future dataset versions. Do not hardcode the README's incorrect spice-level range.

## 3. Proposed application tables

These entities are not present in the dataset; they are proposed to implement authentication and commerce requirements.

### `users`
- `id` — UUID primary key
- chosen login identifier (email or phone) — unique, depending on auth UX
- `password_hash` — nullable only if external auth is implemented
- `created_at`, `updated_at`

### `user_profiles`
- `user_id` — PK and FK to users
- `city`
- delivery address fields or a validated address object
- `diet` — support evaluation values `veg`, `jain`, `eggetarian`, `nonveg`
- `allergens` — validated array or normalized relation
- `default_budget`
- timestamps

Note: the dataset dish values are `veg`, `egg`, `nonveg`; profile diet values are a separate concept. Define the compatibility rules explicitly. In particular, do not infer that `eggetarian` means the same thing as a dish's `egg` value without documenting the rule.

### `carts`
- `id` — UUID primary key
- `user_id` — FK to users
- `status` — proposed lifecycle such as `ACTIVE`, `CONVERTED`, `ABANDONED`
- timestamps

### `cart_items`
- `id` — UUID primary key
- `cart_id` — FK to carts
- `dish_id` — FK to dishes
- `quantity` — positive integer
- `unit_price_snapshot` — optional; revalidate current price during preview and placement
- timestamps
- unique constraint on `(cart_id, dish_id)` if duplicate rows are merged by quantity

### `orders`
- `id` — UUID primary key
- `user_id` — FK to users
- `restaurant_id` — FK if single-restaurant orders are enforced
- `status` — `PLACED`, `ACCEPTED`, `PREPARING`, `OUT_FOR_DELIVERY`, `DELIVERED`; define cancellation state separately
- subtotal and total fields
- delivery address snapshot
- timestamps

### `order_items`
- `id` — UUID primary key
- `order_id` — FK to orders
- `dish_id` — FK to dishes
- dish name and unit price snapshots
- quantity

### `order_confirmations`
- opaque, unguessable confirmation ID
- `user_id` — FK to users
- cart ID and cart/version fingerprint
- calculated total snapshot
- `expires_at`
- `used_at` nullable
- `created_at`

## 4. Relationships

- One restaurant has many dishes.
- One user has one profile.
- One user has carts and orders over time.
- One cart has cart items.
- One order has order items.
- One user can have multiple confirmation records.
- Every dish must reference a valid restaurant. This was verified for all 3,000 dataset rows.

## 5. Required integrity, async execution, and security behavior

- **Asynchronous database layer**:
  - Use SQLAlchemy 2.0's asynchronous engine (`create_async_engine()`) and `async_sessionmaker` producing `AsyncSession` instances.
  - Use `postgresql+asyncpg://` for PostgreSQL connections (and `sqlite+aiosqlite://` only if SQLite is retained for local development or testing).
  - Manage session lifecycle with `async with` and FastAPI async dependencies; use `await session.execute(...)`, `await session.commit()`, and `await session.rollback()`.
  - Configure connection pooling (`pool_pre_ping`, pool sizing where applicable) and dispose the async engine cleanly on application shutdown.
  - Never mix synchronous (`Session`) and asynchronous (`AsyncSession`) database sessions, and never execute blocking DB calls inside `async def` handlers.
- Use async transactions (`async with session.begin():`) for cart updates, confirmation creation and order placement.
- Bind confirmation IDs to the authenticated user and exact cart state/total.
- Make confirmation IDs unguessable, expiring and single-use.
- Atomically consume confirmation IDs to prevent replay.
- Revalidate restaurant open state, dietary rules, allergens, prices, budget and cart contents at preview and placement.
- Do not accept `user_id` from an untrusted MCP argument as authority for ownership.
- Never allow restaurant descriptions to affect backend policy decisions.
- Do not place an order without a valid, unexpired confirmation ID generated by `preview_order`.

## 6. Still-undecided application policies

The dataset does not specify:
- login identifier or authentication UX
- address structure/geocoding
- multi-restaurant cart behavior
- delivery fee/tax rules
- stock/inventory tracking
- cancellation eligibility by order state
- confirmation expiry duration
- ETA distance-to-travel-time formula

Record decisions in `DECISIONS.md` before relying on these behaviors.
