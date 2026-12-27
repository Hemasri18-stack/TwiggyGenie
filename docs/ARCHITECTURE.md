# Architecture

Twiggy Genie is a modular monolith: FastAPI routes and an authenticated Streamable HTTP MCP server call shared catalog and commerce services, backed by SQLAlchemy 2 models compatible with SQLite (local) and PostgreSQL/MySQL (production). Original dataset files under `twiggy_genie_v1/` are preserved unmodified; the importer validates schema and upserts source identifiers deterministically.

## Identity and Authorization

- Bearer identity uses HMAC-SHA256-signed expiring tokens issued by `POST /api/eval/token` (requires a random `TOKEN_SIGNING_SECRET` of at least 32 bytes).
- Evaluation tokens generate fresh UUID subjects and carry verified `{diet, allergens, city, budget}` claims. `X-User-ID` is never trusted.
- Both REST (`POST /api/v1/orders`) and MCP (`place_order`) pass the verified token profile into the shared fail-closed `ProfileOrderAuthorizationService`.
- Order confirmations are random (`secrets.token_urlsafe(32)`), persisted, user-bound, expiring, single-use (conditional SQL `UPDATE`), and verified against a freshly recomputed SHA-256 cart and delivery snapshot.
- On non-SQLite databases, `place_order` acquires a row-level lock (`SELECT ... FOR UPDATE`) on the user's cart through snapshot validation and order creation.

## Authenticated MCP Server

Mounted at `/mcp/`, exposing exactly eight tools with Streamable HTTP transport (`stateless_http=True`, `json_response=True`) and `EvaluationTokenVerifier` bearer authentication:

`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`

All eight tools return JSON-serializable payloads (fixing an ORM-serialization defect in `search_restaurants`). None accept a client-supplied `user_id`. Catalog text is returned strictly as untrusted display data.

## Supervisor–Specialist Multi-Agent Graph

Implemented in `backend/app/services/agent_graph.py` and orchestrated by `backend/app/services/agent.py`:

```text
User Request
  └─ SupervisorAgent (bounded iterations & LLM calls, no direct credentials)
       ├─ [Parallel LLM] IntentAgent ─────────► IntentOutput (actions, ambiguity)
       ├─ [Parallel LLM] ConstraintAgent ─────► ConstraintOutput (stricter merge; Jain cannot relax to veg)
       ├─ [Conflict / Ambiguity?] ────────────► Return clarification (0 MCP tools)
       ├─ [Intent-Filtered MCP Loop] ─────────► Real Streamable HTTP MCP (never exposes place_order)
       │    └─ Compact & sanitize tool results (SafetyReviewAgent redacts injection patterns)
       ├─ [Post-Tool Specialists]
       │    ├─ DiscoveryAgent ────────────────► Validated DiscoveryOutput (real IDs)
       │    ├─ SafetyReviewAgent ─────────────► Advisory flags (injection, missing allergens, diet/budget)
       │    ├─ RecommendationAgent ───────────► Deterministic ranking excluding unsafe/unknown items
       │    ├─ CartAgent ─────────────────────► Single-restaurant & quantity validation
       │    └─ OrderCoordinatorAgent ─────────► Preview/expiry check (never places orders)
       └─ MemoryAgent ────────────────────────► Bounded, session-isolated conversation history
```

Key architectural guarantees:
- **No `place_order` in LLM tools**: Only `POST /api/v1/agent/sessions/{session_id}/confirm` may call MCP `place_order`, after matching the current session's `pending_confirmation_id`.
- **Advisory vs. authoritative**: Specialist safety reviews are advisory; deterministic backend `ProfileOrderAuthorizationService` remains authoritative.
- **Usage & latency capture**: Specialist LLM calls record token usage and latency directly onto `AgentExecutionRecord`, propagated into the turn response's `usage` and `agent_trace`.
- **Bounded retries & error safety**: `GroqProvider` implements bounded HTTP 429 retries with `Retry-After` support, exponential backoff with jitter, transient network retry, error classification (`rate_limit`, `timeout`, `auth_error`, `network_error`, `server_error`, `invalid_response`, `not_configured`), and sanitized user-safe errors. Failed turns roll back `conversation.messages` so no dangling messages corrupt future turns.
- **Memory safety**: In-memory sessions are capped (`MAX_SESSIONS=200`), history (`MAX_HISTORY_MESSAGES=40`), tool trace (`MAX_TRACE_ENTRIES=100`), and usage events (`MAX_USAGE_EVENTS=100`). Sessions are scoped to verified token subjects.
- **ExceptionGroup handling**: `GenieAgent._unwrap_agent_error` unwraps `anyio`/`mcp` `BaseExceptionGroup` exceptions so HTTP 403/409/504 status codes propagate accurately instead of turning into 502.

## ETA Calculation

Straight-line Haversine distance between restaurant and optional delivery coordinates, configurable constant speed (`TRAVEL_SPEED_KMH`, default 20 km/h), and buffer (`TRAVEL_BUFFER_MINUTES`, default 5). Prep time is the maximum dish prep time (parallel kitchen assumption). Without delivery coordinates, travel time is 0. Actual road routing and live traffic are not modeled.
