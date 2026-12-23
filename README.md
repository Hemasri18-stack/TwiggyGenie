# Twiggy Genie

Part 1 is a FastAPI modular monolith backed by SQLAlchemy. The source dataset is in `twiggy_genie_v1/`; seed and runtime files do not modify it.

## Setup

From a working Python 3.11+ virtual environment:

```powershell
python -m pip install -r backend/requirements.txt
Copy-Item backend/.env.example backend/.env
Set-Location backend
python scripts/seed_database.py
python -m uvicorn app.main:app --reload
```

The API is at `http://127.0.0.1:8000`; OpenAPI is at `/docs`. Local commerce routes require `DEV_AUTH_ENABLED=true` and `APP_ENV=development`, then accept a development-only `X-User-ID` header. Replace that dependency with Part 2 authentication for integration. Order placement remains blocked until Part 4 overrides the authorization dependency.

## Tests

Run from `backend/`:

```powershell
python -m pytest tests -q
```

Current environment caveat: `.venv` currently points at a missing base interpreter. See `PROJECT_STATUS.md` before using `.venv` commands.
