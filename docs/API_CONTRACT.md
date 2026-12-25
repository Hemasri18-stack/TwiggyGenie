# API Contract

Commerce base path: `/api/v1`; evaluation token endpoint: `POST /api/eval/token`, accepting `{diet,allergens,city,budget}` and returning `{token}`. Diet is veg/jain/eggetarian/nonveg. The endpoint returns a fresh signed bearer token when a 32-byte signing secret is configured. All commerce routes require `Authorization: Bearer <token>`; `X-User-ID` is never trusted.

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
| POST `/orders/preview` | Optional `{ "lat": 12.9, "lng": 77.6 }` | Preview plus short-lived `confirmation_id`; 409 empty cart/unavailable restaurant |
| POST `/orders` | `confirmation_id`, optional delivery and `idempotency_key` | Order snapshot; 503 until Part 4 authorization hook is configured; confirmation is user/cart/delivery bound, expiring, and single use |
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

Order placement additionally requires a valid preview confirmation. The order authorization service intentionally rejects placement until Part 4 provides a real policy implementation.
