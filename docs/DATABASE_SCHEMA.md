# Database Schema

SQLAlchemy 2 models target SQLite locally and PostgreSQL. Foreign keys are enabled by schema design; SQLite runtime pragma enforcement should be explicitly configured before relying on it. IDs from the source are preserved for restaurants and dishes.

## Entities

- `restaurants`: exact dataset attributes and source ID primary key. Indexes support name, city, cuisine, and open-state lookup.
- `dishes`: exact dataset attributes and source ID primary key; FK to restaurant. Allergen list is stored as JSON labels; blank becomes SQL NULL and remains unknown. Numeric prices use `NUMERIC(10,2)`.
- `carts`: one persistent cart per trusted user subject, unique user ID, optional single restaurant ID.
- `cart_items`: unique dish per cart, positive quantity check, FKs to cart and dish. A cart is deliberately single-restaurant.
- `orders`: generated UUID, user subject, restaurant, status, total and prep/travel snapshots, optional delivery coordinates, ETA, and unique per-user idempotency key.
- `order_items`: immutable name, quantity, unit price, and line-total snapshots.
- `order_status_history`: append-only lifecycle events with UTC timestamps.

Timestamps are timezone-aware UTC values in application code. Clients should convert for display. Fees are zero because the competition data defines no fee schedule; no fee is fabricated. The application currently uses `create_all` for local startup; Alembic migrations are still to be added before a persistent deployment.

User profiles are not stored in Part 1: Part 2 owns token/profile authentication. Commerce rows use the trusted subject provided by the authentication dependency.
