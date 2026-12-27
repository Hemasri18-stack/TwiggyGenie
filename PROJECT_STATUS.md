# Twiggy Genie Project Status

## Competition Completion Pass (2026-12-27)

### Resolved bugs & improvements
- **Multi-agent typing bug fixed (`backend/app/services/agent_graph.py`)**: `AgentState.recommendation_results` changed from `list[dict[str, Any]]` to `list[str]` matching `RecommendationOutput.ranked_candidate_ids` (fixed the failing baseline test).
- **Stricter verified diet preservation**: `_effective_constraints` now enforces `jain < veg < eggetarian < nonveg` so a broader request diet (e.g., `veg`) can never silently relax a stricter verified profile (`jain`).
- **Genuine specialist execution**: Implemented deterministic post-tool execution on real MCP outputs for `DiscoveryAgent`, `SafetyReviewAgent`, `RecommendationAgent`, `CartAgent`, and `OrderCoordinatorAgent` (zero extra LLM calls per turn). `SafetyReviewAgent` detects prompt injection (e.g. `R023`/`R058`/`R118`), unsupported safety claims, missing allergen metadata, dietary violations, allergen conflicts, and budget violations.
- **Groq reliability & observability (`backend/app/services/agent.py`)**: Added jittered exponential backoff (with `Retry-After`), transient network retry, error classification (`rate_limit`, `timeout`, `auth_error`, `network_error`, `server_error`, `invalid_response`, `not_configured`), per-call `latency_ms`, specialist LLM token usage propagation, history rollback on failed turns, bounded memory caps (`MAX_SESSIONS=200`), and compact/injection-redacted catalog payloads for the LLM view.
- **MCP `search_restaurants` serialization bug fixed (`backend/app/mcp_server.py`)**: Serialized SQLAlchemy `Restaurant` ORM objects into plain JSON-serializable dicts (preserving tool name, input schema, and auth).
- **`ExceptionGroup` propagation fix (`backend/app/services/agent.py`)**: Added `_unwrap_agent_error()` so `AgentError` (403/409/504) raised inside `anyio`/`mcp` task groups is no longer masked as 502.
- **Non-SQLite row-level cart lock (`backend/app/services/commerce.py`)**: Added `SELECT ... FOR UPDATE` on `Cart` inside `place_order` for PostgreSQL/MySQL dialects.
- **Frontend fixes (`frontend/src/App.tsx`, `frontend/src/types.ts`)**: Fixed literal `?` glyphs to `★`/`₹`, scoped hero to discover home view, fixed `#discover` anchor, improved dish dietary/spice/allergen display, added profile/sign-out button, reset agent state on re-onboarding/401, expanded order preview with prep/travel/items, and surfaced `Safety review notes` and `Tool & agent activity` panels.
- **Hygiene & config**: Updated `.gitignore` (`.venv-repaired/`, `.playwright-mcp/`, `node_modules/`, `dist/`, temp eval files); added `frontend/.env.example`.

### Verified test results (2026-12-27)
- Backend full suite (`python -m pytest tests -q`): **89 passed, 2 skipped, 1 warning (19.34s)** — 0 failures.
- Opt-in live Groq + live MCP tests (`RUN_LIVE_GROQ_TESTS=1 python -m pytest tests/test_agent.py -k groq -q`): **3 passed, 4 deselected, 1 warning (9.11s)**.
- Frontend: `npm.cmd run build` (0 errors, 237ms), `npm.cmd run lint` (0 warnings, 0 errors), `npm.cmd test` (4/4 passed).
- Evaluation (`backend/scripts/run_evaluation.py`):
  - Deterministic (scripted LLM + real MCP + real 120/3,000 catalog): **28/28 passed (100%)**, 0% constraint violations, 0% safety violations.
  - Live Groq (`openai/gpt-oss-120b`) + real MCP (10 cases): **8/10 passed (80%)**, 0% constraint violations, 0% safety violations, 17,628 tokens (11,959 prompt + 5,669 completion); `E01` failed with Groq HTTP 400 -> 502, `E02` hit Groq HTTP 429 after retry exhaustion.

### Secret scan
- Full Git history scanned: 0 Groq/OpenAI/GitHub/AWS/private-key patterns found; only `backend/.env.example` ever committed.

### Remaining limitations
- Live deployment to a cloud host has not been performed (no deployment credentials configured).
- Agent sessions are process-local in memory.
- Alembic migrations are not yet generated (uses `create_all()`).
- Groq developer/free-tier TPM quota causes frequent `Retry-After: 6s` waits during sustained live bursts (limiting live eval batch to 10 cases).
- 875/3,000 source dishes have blank/unknown allergen metadata (`None` / JSON `'null'`), which fail closed at authorization time by design.
- Dataset defines no fee schedule (fees remain `0.00`); ETA uses Haversine straight-line distance without live traffic.
- UI photos use remote Unsplash URLs with CSS fallbacks.
