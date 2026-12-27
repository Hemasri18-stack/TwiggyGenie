# Changelog

All timestamps are in IST (UTC+05:30). Changes are tracked from the initial workspace baseline.

## 2026-12-27 — Competition completion, live bug fixes, evaluation, and docs

- Fixed `AgentState.recommendation_results` typing (`list[str]`) and prevented `_effective_constraints` from relaxing stricter `jain` verified profiles to `veg`.
- Wired genuine deterministic post-tool execution for `DiscoveryAgent`, `SafetyReviewAgent` (prompt-injection detection/redaction, unsupported safety claims, missing allergen metadata, diet/budget checks), `RecommendationAgent` (metadata-grounded ranking excluding unknown/unsafe items), `CartAgent`, and `OrderCoordinatorAgent`.
- Upgraded `GroqProvider` with jittered exponential backoff, `Retry-After`, transient network retry, error classification, per-call `latency_ms`, and specialist LLM usage propagation. Added turn history rollback on failure, bounded session/history/trace limits, and compact/injection-redacted LLM tool payloads.
- Fixed real MCP `search_restaurants` bug where raw SQLAlchemy `Restaurant` ORM instances were returned instead of JSON-serializable dicts; added regression assertions in `tests/test_part2.py`.
- Added `GenieAgent._unwrap_agent_error()` so `anyio`/`mcp` `BaseExceptionGroup` wrappers preserve `AgentError` status codes (403/409/504) instead of masking them as 502.
- Added non-SQLite cart row lock (`SELECT ... FOR UPDATE`) in `commerce.place_order`.
- Fixed frontend rating/price `?` glyphs, hero placement, `#discover` anchor, profile/sign-out reset, expanded agent order preview, and added specialist/safety trace panels (`frontend/src/App.tsx`, `frontend/src/types.ts`). Added `frontend/.env.example` and expanded `.gitignore`.
- Created reproducible 28-case evaluation harness (`backend/scripts/run_evaluation.py`) and report (`docs/EVALUATION_REPORT.md`): 28/28 passed in deterministic real-MCP mode; 8/10 passed in live Groq (`openai/gpt-oss-120b`) + real-MCP mode (17,628 tokens, 0% safety/constraint violations).
- Verification: backend `89 passed, 2 skipped` (default); live Groq `3 passed`; frontend build/lint/test all passed.
- Updated `README.md`, `docs/ARCHITECTURE.md`, `docs/API_CONTRACT.md`, `docs/DATABASE_SCHEMA.md`, `docs/DECISIONS.md`, `PROJECT_STATUS.md`, and `docs/EVALUATION_REPORT.md`.

## 2026-12-26 — Groq-backed Genie agent

- Added a configurable Groq Chat Completions adapter, per-user conversation service, authenticated MCP discovery/tool-call loop, provider usage capture, and API routes for session creation, messaging, and explicit preview confirmation.
- Connected the assistant UI to the agent API with conversation history, tool-call trace, live cart and preview state, loading/error handling, and a separate explicit confirm-and-place action. The model is not offered `place_order` as a regular tool.
- Added scripted-provider agent tests that use real authenticated MCP HTTP requests, plus opt-in genuine Groq tests when credentials are configured. Backend tests could not run because the configured virtualenv base interpreter is missing; frontend build, lint, and four tests passed.
- Updated README, architecture, and API contract documentation. Agent sessions are process-local; pricing is not inferred from token counts, and the original intent set has not been evaluated.

## 2026-12-26 — Phase 1 multi-agent foundation

- Added a typed supervisor graph and independent specialist roles in `backend/app/services/agent_graph.py`. Intent and constraint analysis run concurrently, recommendation/safety specialists run for applicable candidate requests, and validated intent filters ordinary MCP tool availability.
- Added frozen verified-profile state, structured task/result/message/execution contracts, bounded provider-call and delegation limits, clarification on profile conflicts, and tests using an explicitly mocked provider.
- The explicit order confirmation and backend authorization flow remain the only placement route. This phase does not change the eight MCP tool schemas or REST contract. Backend tests remain unverified in this shell because its Python base interpreter is missing.

## 2026-12-23 — Initial baseline and blocked acquisition

- `PROJECT_STATUS.md` — CREATED, then MODIFIED. Recorded the empty non-Git workspace baseline; updated status with actual dataset retrieval and runtime blockers. Verification: workspace inventory, Git command, and executable discovery. Outcome: no repository; no Python tool found on PATH.
- `data/original/`, `data/source/`, `docs/`, `backend/` — CONFIGURED. Created intended project directories. Verification: directory listing. Outcome: directories present; no dataset files.
- `docs/DATASET_AUDIT.md` — CREATED. Recorded actual failed retrieval attempts and explicitly left dataset metrics unreported. Verification: no source archive exists. Outcome: audit remains BLOCKED.
- No tests run; no implementation exists to test.

## 2026-12-23 — Dataset location corrected and audited

- `twiggy_genie_v1/` — INSPECTED, preserved. Found user-provided extracted JSON/CSV files and README in the workspace. Verification: PowerShell JSON/CSV parsing, record/ID/reference/duplicate/value checks, and SHA-256 for each source file. Outcome: 120 restaurants, 3,000 dishes, 40 intents; no original ZIP found.
- `docs/DATASET_AUDIT.md` — MODIFIED. Replaced blocked placeholder with observed schemas, distributions, anomalies, prompt-injection records, and source-file checksums. Verification: measured from the source files; details documented. Outcome: audit completed for extracted files, original archive provenance remains pending.
- `PROJECT_STATUS.md` — MODIFIED. Marked dataset inspection complete and corrected completion estimate to 12%; Python runtime remains the implementation blocker.
- No code tests run; Python is not available on PATH.

## 2026-12-24 00:10 IST — First backend implementation

- `backend/requirements.txt`, `backend/.env.example`, `.gitignore` — CREATED. Added dependency ranges, environment settings, and ignores for virtualenv, secrets, runtime DBs, caches, and generated seed report. No packages installed because the configured interpreter does not start.
- `backend/app/` — CREATED. Added configuration, SQLite/PostgreSQL SQLAlchemy session/base, dataset-backed restaurant/dish models, commerce models, Pydantic schemas, catalog/commerce services, auth and order-authorization dependencies, versioned FastAPI routes, and app startup/error handling. Decisions: single-restaurant cart, integer INR source prices represented as Decimal/Numeric, zero fees, unknown allergens remain NULL, JSON allergen arrays, max-item prep estimate plus straight-line Haversine travel, default-deny order authorization.
- `backend/scripts/seed_database.py` — CREATED. Validates source JSON and deterministically upserts by source ID, reports rejected records, and preserves source anomalies. Spice level 0 is accepted because 430 source rows have it.
- `backend/tests/` — CREATED. Added API, ownership, cart, ETA, authorization/lifecycle, and import idempotence/integrity tests. Verification not completed because Python cannot start.
- `docs/API_CONTRACT.md`, `docs/DATABASE_SCHEMA.md`, `docs/ARCHITECTURE.md` — CREATED. Documented routes, persistence choices, and integration boundaries.
- `docs/DECISIONS.md`, `HANDOFF.md`, `PROJECT_STATUS.md`, `README.md` — MODIFIED. Recorded implementation scope and environment blocker, setup/test commands, and remaining integration work.
- Environment verification: `.venv\Scripts\python.exe --version` failed with `No Python at '"C:\Users\Hemasri.S\AppData\Local\Programs\Python\Python311\python.exe"'`; direct Python 3.11 and `C:\Python314\python.exe` probes were not recognized.
- Test attempt: from `backend/`, `..\.venv\Scripts\python.exe -m pytest tests -q` failed before pytest startup with the same missing-base-Python message. Result: BLOCKED, no tests executed.
- Follow-up code review: changed allergen persistence from delimited text to JSON arrays; maps empty dataset arrays to NULL (unknown); implemented deterministic sorting, price-budget/availability filters, explicit SQLite FK enforcement, database checks, and consistent validation error encoding. Added `.gitignore` and setup README. Verification: source inspected; runtime verification remains blocked.

## 2026-12-24 — Missing SQLAlchemy model import correction

- `backend/app/models/commerce.py` — MODIFIED. Imported SQLAlchemy `Float`, required by `Order.delivery_lat` and `Order.delivery_lng`; the missing import caused pytest collection to raise `NameError`. Inspected imports/types in `catalog.py` and `commerce.py`; no other missing SQLAlchemy type imports found. Tests were not run, per request; user will rerun pytest.
- `CHANGELOG.md`, `PROJECT_STATUS.md` — MODIFIED. Recorded the collection defect, exact correction, inspection, and pending user test rerun.

## 2026-12-24 — Live API empty catalog investigation (read-only)

- `backend/app/core/config.py`, `backend/app/database/session.py`, `backend/app/main.py`, and `backend/scripts/seed_database.py` — INSPECTED. Config fallback is relative `sqlite:///./twiggy.db`; app startup creates tables only; importer defaults to workspace `twiggy_genie_v1/` and writes `data/import_report.json`; both use shared engine/session configuration.
- `backend/twiggy.db` — INSPECTED READ-ONLY with Node's built-in SQLite reader. Tables exist; counts: 0 restaurants, 0 dishes, 0 carts, 0 cart items, 0 orders. No database writes performed.
- Environment/config evidence: no root or backend `.env`, no `DATABASE_URL` in the investigation process; no `import_report.json` found. Current DB file is `backend/twiggy.db` (122,880 bytes; timestamp 2026-12-24 00:24 local). Dataset JSON input files are present in `twiggy_genie_v1/`.
- Finding: app database is empty because startup schema initialization does not seed the catalog. No successful CLI import is evidenced. Both app and importer share configuration if run from the same working directory; because the URL is relative, differing working directories select different files.
- Recommended correction: run the existing importer from `backend/`, then inspect its report and the configured DB counts. Not run; awaiting approval as requested. No code/data/database changes were made.

## 2026-12-26 — Part 4 final security review

- `PROJECT_STATUS.md` — Updated Part 4 status and test evidence from the latest user-reported local runs: `python -m pytest tests/test_safety.py -q` (29 passed) and `python -m pytest tests -q` (54 passed, 1 warning). These results were supplied by the user and were not rerun during this documentation-only review.
- Read-only review confirmed REST and MCP order placement both obtain profile claims from verified bearer-token contexts and call the shared `ProfileOrderAuthorizationService` through `commerce.place_order`. Client-supplied profile fields are not used by the order route.
- Reviewed confirmation ownership, expiration, conditional single-use update, cart/delivery snapshot comparisons, and REST/MCP rollback handling. Existing tests cover failed-policy rollback and replay; the MCP test exercises the placement tool function and shared service path.
- Remaining limitations recorded in `PROJECT_STATUS.md`: cart rows are not locked against a concurrent cart mutation between snapshot read and order creation on databases with read-committed isolation; malformed unhashable dish `veg_type` values can raise instead of returning a fail-closed `CommerceError`; current preview fees are zero; the catalog has no dish-description field or independent allergen/diet metadata provenance validation; the frontend still exposes preview only rather than calling order placement; and the MCP placement test mocks the verified token context instead of exercising the complete HTTP auth middleware.
- No implementation code, dataset, or database was changed. No commit or push was made.
