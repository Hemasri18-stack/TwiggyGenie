# Changelog

All timestamps are in IST (UTC+05:30). Changes are tracked from the initial workspace baseline.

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
