# API Contract

Commerce base path: `/api/v1`; evaluation token endpoint: `POST /api/eval/token`, accepting `{diet, allergens, city, budget}` (`diet` in `veg`, `jain`, `eggetarian`, `nonveg`) and returning `{token}`. All commerce and agent routes require `Authorization: Bearer <token>`; `X-User-ID` is never trusted.

## Health

| Method and path | Response |
|---|---|
| `GET /health` | `{"status": "ok"}` |

## Catalog

| Method and path | Parameters/body | Response and errors |
|---|---|---|
| `GET /api/v1/restaurants` | Optional `q`, `city`, `cuisine`, `is_open`, `max_price_band` (1–4), `budget` (INR), `sort_by` (`id`, `name`, `rating`, `price_band`), `descending`, `limit` (1–100), `offset` | Page `{items, total, limit, offset}`; budget requires at least one dish at or below the amount; 422 on invalid query |
| `GET /api/v1/restaurants/{restaurant_id}` | Path ID | Restaurant record; 404 if absent |
| `GET /api/v1/restaurants/{restaurant_id}/menu` | Path ID | Array of dish records; 404 if restaurant absent |
| `GET /api/v1/dishes` | Optional `q`, `restaurant_id`, `max_price`, `veg_type`, `jain_friendly`, `allergen_free`, `available`, `cuisine`, `limit`, `offset` | Page of dish records. `allergen_free` excludes `null`/unknown metadata; `available` follows restaurant `is_open` |
| `GET /api/v1/dishes/{dish_id}` | Path ID | Dish record; 404 if absent |

## Cart (authenticated)

| Method and path | Body | Response and errors |
|---|---|---|
| `GET /api/v1/cart` | None | `{restaurant_id, items, subtotal, fees, total}` (fees are `"0.00"`) |
| `POST /api/v1/cart/items` | `{"dish_id": "D0001", "quantity": 1}` | Updated cart; 404 dish missing; 409 restaurant closed or mixed restaurant; 422 invalid quantity (1–99) |
| `PATCH /api/v1/cart/items/{dish_id}` | `{"quantity": 2}` | Updated cart; 404 item absent; 422 invalid quantity |
| `DELETE /api/v1/cart/items/{dish_id}` | None | Updated cart |
| `DELETE /api/v1/cart` | None | Empty cart |

## Orders (authenticated)

| Method and path | Body | Response and errors |
|---|---|---|
| `POST /api/v1/orders/preview` | Optional `{"lat": 12.9, "lng": 77.6}` | Preview plus short-lived `confirmation_id`; 409 empty cart / unavailable restaurant |
| `POST /api/v1/orders` | `{"confirmation_id": "...", "delivery": ..., "idempotency_key": ...}` | 201 order snapshot after verified-profile policy authorization; 403 policy denied (rolled back); 409 invalid/expired/replayed/changed snapshot |
| `GET /api/v1/orders` | None | Current user's orders |
| `GET /api/v1/orders/{order_id}` | None | User-scoped order and status history; 404 absent or other owner |
| `POST /api/v1/orders/{order_id}/cancel` | None | Cancelled order if status is `PLACED` or `ACCEPTED`; 404 owner mismatch; 409 invalid transition |

## Agent (authenticated)

All agent endpoints require the same signed bearer token. The session subject and dietary profile come exclusively from verified token claims.

| Method and path | Body | Response |
|---|---|---|
| `POST /api/v1/agent/sessions` | None | `201 {"session_id": "..."}` |
| `POST /api/v1/agent/sessions/{session_id}/messages` | `{"message": "..."}` | `{"session_id", "response", "trace", "agent_trace", "safety_findings", "usage", "preview", "cart", "pending_confirmation_id"}` |
| `POST /api/v1/agent/sessions/{session_id}/confirm` | `{"confirmation_id": "..."}` | Places only the current session's explicitly confirmed preview via authenticated MCP `place_order`; returns order, trace, refreshed cart, and cleared preview. 409 if confirmation does not match or backend policy rejects. |

`agent_trace` lists each specialist executed during the turn (`agent`, `status`, `duration_ms`, `error`, `usage`). `safety_findings` contains advisory findings from `SafetyReviewAgent` (e.g., detected prompt injection, missing allergen metadata, dietary/budget conflicts). `usage` includes provider-reported token usage from both supervisor and specialist LLM calls.

## Error Format

All application errors return JSON:

```json
{"error": {"detail": "...", "code": "commerce_error|http_error|validation_error"}}
```

Agent provider failures return sanitized messages with HTTP `429` (rate limit), `502` (provider/auth/network/MCP), `503` (unconfigured), or `504` (timeout). Provider keys and raw private error bodies are never returned.
