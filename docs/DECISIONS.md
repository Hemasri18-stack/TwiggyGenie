# Architecture Decisions

## D-001: Modular monolith with shared services
- **Status:** Active.
- **Decision:** FastAPI REST routes and FastMCP tools share `catalog` and `commerce` services with SQLAlchemy 2 models (SQLite local, PostgreSQL/MySQL compatible).
- **Reason:** Minimizes duplication and guarantees identical business and safety rules across REST and MCP.

## D-002: Ground schemas in actual dataset
- **Status:** Active.
- **Decision:** Preserve exact source records (`120` restaurants, `3,000` dishes, `40` intents), including spice level `0` and prompt-injection descriptions (`R023`, `R058`, `R118`), and treat blank allergens as unknown (`None`).

## D-003: Keep `/api/eval/token` isolated from commerce routes
- **Status:** Active.
- **Decision:** HMAC-SHA256 signed expiring evaluation tokens with verified profile claims; `X-User-ID` is never trusted.

## D-004: Single-restaurant cart
- **Status:** Active.
- **Decision:** Reject dishes from a different restaurant until the cart is cleared.

## D-005: No invented checkout fees
- **Status:** Active.
- **Decision:** Fees remain `0.00` because the competition dataset defines no fee schedule.

## D-006: Fail-closed order authorization
- **Status:** Active.
- **Decision:** Base `OrderAuthorizationService` denies by default (503). Production REST and MCP placement use `ProfileOrderAuthorizationService` with verified token profile claims, single-use confirmation consumption, and snapshot digest verification. Transaction rolls back on any policy denial.

## D-007: Hybrid supervisor–specialist multi-agent orchestration
- **Status:** Active (updated 2026-12-27).
- **Decision:** Run `IntentAgent` and `ConstraintAgent` concurrently via LLM with typed Pydantic contracts and usage tracking. Run `DiscoveryAgent`, `SafetyReviewAgent`, `RecommendationAgent`, `CartAgent`, and `OrderCoordinatorAgent` deterministically on real MCP tool outputs to enforce strict zero-extra-LLM-call safety review, prompt-injection redaction, metadata-grounded ranking, single-restaurant validation, and explicit confirmation coordination. `MemoryAgent` maintains bounded session-isolated history.
- **Reason:** Avoids multiplying Groq TPM/RPM calls per user turn while delivering genuine typed specialist responsibilities, traceability, and defense-in-depth against untrusted catalog data.

## D-008: Never expose `place_order` to the LLM
- **Status:** Active.
- **Decision:** The LLM receives only the intent-filtered subset of the 7 ordinary MCP tools. Only `POST /api/v1/agent/sessions/{session_id}/confirm` can initiate MCP `place_order`.

## D-009: Preserve stricter verified diet constraints
- **Status:** Active (added 2026-12-27).
- **Decision:** `_effective_constraints` uses a strictness ranking (`jain < veg < eggetarian < nonveg`) so a broader request constraint (e.g., `veg`) can never silently relax a stricter verified profile (`jain`).

## D-010: Compact & sanitize MCP catalog payloads for LLM context
- **Status:** Active (added 2026-12-27).
- **Decision:** Keep full tool results in `trace` for auditing, while sending compact, injection-redacted catalog views plus deterministic `SafetyReviewAgent` flags to the LLM.
- **Reason:** Cuts prompt token usage sharply to reduce Groq TPM 429 errors and prevents untrusted catalog descriptions from steering the model.
