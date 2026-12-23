# Part 1 Handoff

## Current state

Backend code and test cases have been created, but execution is blocked by a stale virtual environment. `.venv/pyvenv.cfg` points at `C:\Users\Hemasri.S\AppData\Local\Programs\Python\Python311\python.exe`; running the requested venv interpreter reports `No Python at ...`. The extracted user-provided dataset is present at `twiggy_genie_v1/` and has been audited; original ZIP is absent. See [PROJECT_STATUS.md](PROJECT_STATUS.md) and [docs/DATASET_AUDIT.md](docs/DATASET_AUDIT.md).

## Planned integration boundaries

- Part 2 owns authentication and `POST /api/eval/token`. Part 1 should receive a trusted authenticated subject from a dependency; user identity must not come from request bodies.
- Part 4 owns safety and final transaction authorization. Order placement should call an injectable `OrderAuthorizationService` before committing; no fake confirmation is considered secure.
- Part 2 MCP tools should call the Part 1 service layer, never database internals.

## Setup and tests

Install Python 3.11+ at the location recorded in `.venv/pyvenv.cfg`, or recreate `.venv` using the available Python 3.11+ interpreter. Then run `..\.venv\Scripts\python.exe -m pip install -r requirements.txt`, `..\.venv\Scripts\python.exe scripts\seed_database.py`, and `..\.venv\Scripts\python.exe -m pytest tests` from `backend/`.

## Exact next steps

1. Repair/recreate the Python virtual environment and install dependencies.
2. Run the importer twice and inspect the generated report/database counts.
3. Run the full test suite and fix any failures.
4. Run the API locally and validate its OpenAPI routes.
5. Add Alembic migrations and concurrency/idempotency tests before persistent deployment.
6. Integrate Part 2 identity and Part 4 order authorization through the documented dependency hooks.
