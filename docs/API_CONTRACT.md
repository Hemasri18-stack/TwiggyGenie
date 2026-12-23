# API Contract

Base path: `/api/v1`. Requests and responses use JSON. Pagination responses are `{items,total,limit,offset}`. Error responses are FastAPI validation errors or `{ "detail": "..." }` from HTTP exceptions. Catalog routes are public. Commerce routes require trusted identity in production; the current development adapter accepts `X-User-ID` only when `APP_ENV=development` and `DEV_AUTH_ENABLED=true`. There is no `/api/eval/token` endpoint; Part 2 owns it.

## Catalog

| Method and path | Parameters/body | Response and errors |
|---|---|---|
| GET `/restaurants` | Optional `q`, `city`, `cuisine`, `is_open`, `max_price_band` (1–4), `budget` (INR), `sort_by` (`id`, `name`, `rating`, `price_band`), `descending`, `limit` (1–100), `offset` | Page of actual restaurant fields; budget requires at least one dish at or below the amount; 422 on invalid query |
| GET `/restaurants/{restaurant_id}` | Path ID | Restaurant record; 404 if absent |
| GET `/restaurants/{restaurant_id}/menu` | Path ID | Dish records; 404 if restaurant absent |
| GET `/dishes` | Optional `q`, `restaurant_id`, `max_price`, `veg_type`, `jain_friendly`, `allergen_free`, `available`, `cuisine`, `limit`, `offset` | Page of dish records. Allergen filter excludes unknown metadata; `available` follows restaurant `is_open`; 422 on invalid query |
| GET `/dishes/{dish_id}` | Path ID | Dish record; 404 if absent |

## Cart (authenticated)

| Method and path | Body | Response and errors |
|---|---|---|
| GET `/cart` | None | Cart with current prices, item subtotals, zero fees, total |
| POST `/cart/items` | `{ "dish_id": "D0001", "quantity": 1 }` | Updated cart; 404 dish missing; 409 restaurant closed or mixed restaurant; 422 invalid quantity |
| PATCH `/cart/items/{dish_id}` | `{ "quantity": 2 }` | Updated cart; 404 item absent; 422 invalid quantity |
| DELETE `/cart/items/{dish_id}` | None | Updated cart |
| DELETE `/cart` | None | Empty cart |

## Orders (authenticated)

| Method and path | Body | Response and errors |
|---|---|---|
| POST `/orders/preview` | Optional `{ "lat": 12.9, "lng": 77.6 }` | Restaurant, lines, subtotal, fees, total, prep/travel/overall ETA; 409 empty cart/unavailable restaurant |
| POST `/orders` | Optional delivery plus `idempotency_key` | Order snapshot, lifecycle and ETA; 503 until Part 4 authorization hook is configured; 409 unavailable/empty cart |
| GET `/orders` | None | Current user's orders |
| GET `/orders/{order_id}` | None | User-scoped order and history; 404 absent or other owner |
| POST `/orders/{order_id}/cancel` | None | Cancelled order if current status is PLACED or ACCEPTED; 404 owner mismatch; 409 invalid transition |

Example:

```http
POST /api/v1/cart/items
X-User-ID: dev-user
Content-Type: application/json

{"dish_id":"D0001","quantity":2}
```

The `X-User-ID` header is a development-only stand-in and is rejected unless both development settings enable it. It is not production authentication. The order authorization service intentionally rejects placement until Part 4 provides a real policy implementation.
