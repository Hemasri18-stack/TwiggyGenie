# Database Schema

SQLAlchemy 2 models target SQLite locally and PostgreSQL/MySQL in production. Foreign keys are explicitly enabled on SQLite via pragma. Source IDs are preserved for restaurants and dishes.

## Entities

- `restaurants`: exact dataset attributes and source ID primary key (`R001`–`R120`). Indexes on `name`, `city`, `cuisine`, `is_open`. Check constraints on `rating` (0–5), `price_band` (1–4), `lat` (-90–90), `lng` (-180–180).
- `dishes`: exact dataset attributes and source ID primary key (`D0001`–`D3000`); FK to `restaurants.id` (`ON DELETE CASCADE`). `allergens` is stored as JSON array or JSON `null` (blank source values become `None` — unknown, never safe). `price` uses `NUMERIC(10, 2)`. Check constraints on `price > 0`, `prep_minutes > 0`, `spice_level` (0–5), `rating` (0–5).
- `carts`: one persistent cart per verified user subject (`UNIQUE(user_id)`), optional single `restaurant_id` FK.
- `cart_items`: `UNIQUE(cart_id, dish_id)`, check `quantity > 0`, FKs to `carts.id` and `dishes.id`. Single-restaurant rule enforced in `commerce.add_item`.
- `orders`: UUID primary key, `user_id`, optional per-user `idempotency_key` (`UNIQUE(user_id, idempotency_key)`), `restaurant_id`, `status` (constrained enum values), immutable `subtotal`, `fees` (`0.00`), `total` (`NUMERIC(12, 2)`), `prep_minutes`, `travel_minutes`, `eta_minutes`, optional `delivery_lat`/`delivery_lng`, UTC `created_at`.
- `order_items`: immutable snapshot (`dish_id`, `dish_name`, `quantity`, `unit_price`, `line_total`).
- `order_status_history`: append-only lifecycle events with UTC timestamps.
- `order_confirmations`: `id` (primary key, random URL-safe token), `user_id`, `snapshot_hash` (SHA-256 of normalized cart + delivery), `delivery_json`, `expires_at`, `used` (boolean, conditionally updated once to prevent replay).

## Important Notes

- On SQLite, Python `None` in the JSON `allergens` column is stored as JSON literal `'null'` (not SQL `NULL`). SQLAlchemy deserializes it back to Python `None`. Raw SQL queries against `twiggy.db` must check `allergens IS NOT NULL AND allergens != 'null'`.
- Local startup uses `Base.metadata.create_all()`; Alembic migrations are not yet generated and should be added before a long-lived production database deployment.
- User profiles are not persisted in a separate table; verified profile claims live in the signed bearer token.
- Agent conversation sessions are process-local in-memory objects (bounded by `MAX_SESSIONS=200`).
