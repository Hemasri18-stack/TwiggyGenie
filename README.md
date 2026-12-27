# Twiggy Genie

Twiggy Genie is an AI-powered food ordering assistant built with React, TypeScript, FastAPI, SQLAlchemy, an authenticated Streamable HTTP MCP server, and a bounded supervisor–specialist multi-agent architecture backed by the Groq API.

## Competition Summary (≤ 600 characters)

Twiggy Genie is an AI food ordering assistant powered by a FastAPI backend, React frontend, authenticated Streamable HTTP MCP server (8 tools), and a bounded supervisor–specialist multi-agent graph using Groq. It understands natural-language requests, searches 120 restaurants and 3,000 dishes, enforces vegetarian/Jain/eggetarian/non-veg diets, allergen safety, budgets, and prompt-injection redaction, manages single-restaurant carts, and previews orders with ETA. Order placement is never exposed to the LLM and requires explicit confirmation plus fail-closed backend authorization.

## Problem Statement

Natural-language food ordering assistants often fail on strict dietary and allergen safety, exceed budgets, hallucinate unavailable dishes, fall for prompt-injection text embedded in catalog descriptions, or place orders without explicit user consent. Twiggy Genie separates conversational planning (LLM specialists) from authoritative enforcement (deterministic backend policy and single-use confirmation snapshots over authenticated MCP).

## Key Features

- **Real Catalog & Commerce**: 120 restaurants, 3,000 dishes, and 40 sample intents (`twiggy_genie_v1/` preserved unmodified).
- **Authenticated MCP Server (`/mcp/`)**: Exactly 8 tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`) with Streamable HTTP transport and bearer-token verification.
- **Hybrid Multi-Agent Architecture**: `SupervisorAgent`, `IntentAgent`, `ConstraintAgent`, `DiscoveryAgent`, `RecommendationAgent`, `CartAgent`, `SafetyReviewAgent`, `OrderCoordinatorAgent`, and `MemoryAgent` with typed Pydantic contracts, usage/latency tracking, and bounded delegation.
- **Fail-Closed Order Safety**: Verified profile claims in HMAC-signed expiring bearer tokens; user-bound, expiring, single-use confirmation IDs; SHA-256 cart/delivery snapshot validation; transaction rollback on policy denial; non-SQLite row-level cart locking.
- **LLM Never Gets `place_order`**: Only `POST /api/v1/agent/sessions/{session_id}/confirm` may call MCP `place_order`.
- **Prompt-Injection Defense**: `SafetyReviewAgent` detects instruction-like patterns in catalog metadata (`R023`, `R058`, `R118`), redacts flagged text from the LLM-visible view, and keeps backend policy completely isolated from catalog strings.
- **Groq Reliability**: Bounded HTTP 429 retries with `Retry-After`, exponential backoff with jitter, transient network retry, error classification, sanitized error messages, history rollback on failed turns, and compact tool payloads to reduce TPM pressure.
- **React/TypeScript Frontend**: Onboarding, profile persistence, discovery, menus with allergen/spice/Jain metadata, cart management, order preview, tracking, cancellation, Genie assistant with specialist/tool/safety trace panels, explicit confirmation button, mobile responsiveness, and loading/error states.

## Architecture

```text
React/TS Frontend ──(Bearer JWT/HMAC)──► FastAPI (/api/v1/*, /api/eval/token)
                                             ├─ Commerce & Catalog Services (SQLAlchemy)
                                             ├─ GenieAgent (Supervisor + 8 Specialists)
                                             │     ├─ GroqProvider (retries, jitter, usage)
                                             │     └─ Authenticated MCP Client ──► /mcp/ (8 tools)
                                             └─ ProfileOrderAuthorizationService (fail-closed)
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/API_CONTRACT.md](docs/API_CONTRACT.md), [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md), and [docs/DECISIONS.md](docs/DECISIONS.md).

## Technology Stack

- **Backend**: Python 3.11, FastAPI, SQLAlchemy 2, Pydantic Settings, Uvicorn, SQLite (local) / PostgreSQL or MySQL-compatible
- **MCP**: Official Python `mcp` SDK (`FastMCP`, Streamable HTTP, `stateless_http=True`, `json_response=True`)
- **LLM**: Groq OpenAI-compatible Chat Completions API (configurable model & base URL; backend-only key)
- **Frontend**: React 19, TypeScript, Vite, oxlint, Node built-in test runner

## Local Setup

### 1. Environment Configuration

Copy placeholders from `backend/.env.example` to `backend/.env` (never commit `backend/.env`):

```env
DATABASE_URL=sqlite:///./twiggy.db
APP_ENV=development
DEV_AUTH_ENABLED=true
TOKEN_SIGNING_SECRET=<random-secret-at-least-32-bytes>
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
GROQ_API_KEY=<backend-only-groq-api-key>
GROQ_MODEL=openai/gpt-oss-120b
GROQ_BASE_URL=https://api.groq.com/openai/v1
MCP_SERVER_URL=http://127.0.0.1:8000/mcp/
```

For the frontend, optionally copy `frontend/.env.example` to `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Never place `GROQ_API_KEY` or `TOKEN_SIGNING_SECRET` in frontend code or `VITE_*` variables.

### 2. Backend Execution

Using the project virtual environment:

```powershell
Set-Location "E:\TWIGGY GENIE\backend"
& "E:\TWIGGY GENIE\.venv\Scripts\python.exe" scripts/seed_database.py
& "E:\TWIGGY GENIE\.venv\Scripts\python.exe" -m uvicorn app.main:app --reload
```

- Health check: `http://127.0.0.1:8000/health`
- API base: `http://127.0.0.1:8000/api/v1`
- MCP endpoint: `http://127.0.0.1:8000/mcp/`

### 3. Frontend Execution

```powershell
Set-Location "E:\TWIGGY GENIE\frontend"
npm.cmd install
npm.cmd run dev
```

Frontend runs at `http://localhost:5173`.

## Testing

### Backend (from `backend/`)

```powershell
& "E:\TWIGGY GENIE\.venv\Scripts\python.exe" -m pytest tests/test_agent_graph.py tests/test_agent.py tests/test_groq_retry.py -q
& "E:\TWIGGY GENIE\.venv\Scripts\python.exe" -m pytest tests -q
```

Live Groq + authenticated MCP smoke tests are opt-in:

```powershell
$env:RUN_LIVE_GROQ_TESTS="1"
& "E:\TWIGGY GENIE\.venv\Scripts\python.exe" -m pytest tests/test_agent.py -k groq -q
```

### Frontend (from `frontend/`)

```powershell
npm.cmd run build
npm.cmd run lint
npm.cmd test
```

## Evaluation

Run the reproducible 28-case evaluation harness (uses an isolated copy of `backend/twiggy.db` and the real FastAPI + authenticated MCP HTTP server):

```powershell
Set-Location "E:\TWIGGY GENIE\backend"
& "E:\TWIGGY GENIE\.venv\Scripts\python.exe" scripts/run_evaluation.py --mode deterministic
& "E:\TWIGGY GENIE\.venv\Scripts\python.exe" scripts/run_evaluation.py --mode live --delay 4.0
```

See [docs/EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md) for measured results, clearly separating deterministic scripted-LLM runs from live Groq API runs.

## Demo Instructions

1. Start the backend and frontend.
2. Open `http://localhost:5173` and complete onboarding (e.g., diet: `veg`, allergens: `peanut`, city: `Bengaluru`, budget: `500`).
3. Browse **Discover** and open a restaurant menu to inspect dietary, Jain, spice, and allergen labels.
4. Open **Genie assistant** and ask: `"Find open vegetarian restaurants in Bengaluru under 350"`.
5. Expand **Tool & agent activity** to inspect real MCP tool calls, executed specialists, and token usage.
6. Expand **Safety review notes** when catalog items have missing allergen metadata or flagged prompt-injection descriptions (e.g., `Chaat Point 23` / `R023`).
7. Ask Genie to add an item with known allergens and preview the order.
8. Click **Confirm and place this order** to execute the explicit confirmation endpoint and backend authorization.
9. Open **Your orders** to track or cancel the placed order.

## Known Limitations

- Agent sessions are process-local in memory (capped at 200 sessions); restarting the server clears active conversations.
- Groq free/developer tier enforces tight TPM/RPM limits; sustained multi-turn live bursts can trigger HTTP 429 despite bounded retries and compact tool payloads.
- 875 of 3,000 source dishes have blank/unknown allergen metadata (`None` / JSON `'null'`); the authorization engine intentionally fails closed on them.
- The dataset defines no delivery fee schedule, so fees remain `0.00`.
- ETA uses straight-line Haversine distance (20 km/h + 5 min buffer), not live road traffic.
- Database schema uses `Base.metadata.create_all()` locally; Alembic migrations are pending for managed production deployments.
- Evaluation tokens are HMAC-signed local identities; no third-party OAuth/OIDC provider is configured.
- Remote Unsplash URLs are used for UI food photography (with CSS fallback).
