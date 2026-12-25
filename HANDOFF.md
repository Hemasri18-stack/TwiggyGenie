# Part 1 Handoff

## Current state

User independently verified Python 3.11.3, dependency installation, 12 passing baseline tests, successful health/catalog checks, and 120/3,000 imported rows. This assistant's tool context cannot launch `.venv`; it was not modified. New Part 1/2 changes and tests remain unverified. Dataset source remains unchanged.

## Planned integration boundaries

- Part 2 owns authentication and `POST /api/eval/token`. Part 1 should receive a trusted authenticated subject from a dependency; user identity must not come from request bodies.
- Part 4 owns safety and final transaction authorization. Order placement should call an injectable `OrderAuthorizationService` before committing; no fake confirmation is considered secure.
- Part 2 MCP tools should call the Part 1 service layer, never database internals.

## Setup and tests

Install Python 3.11+ at the location recorded in `.venv/pyvenv.cfg`, or recreate `.venv` using the available Python 3.11+ interpreter. Then run `..\.venv\Scripts\python.exe -m pip install -r requirements.txt`, `..\.venv\Scripts\python.exe scripts\seed_database.py`, and `..\.venv\Scripts\python.exe -m pytest tests` from `backend/`.

## Exact next steps

1. From `backend/`, install the added `mcp` dependency and run the full suite.
2. Fix runtime failures in MCP SDK imports, Context request access, and Streamable HTTP auth/session behavior.
3. Run an MCP client integration against `/mcp`, including missing/invalid bearer tests and discovery of exactly eight tools.
4. Verify confirmation replay, expiry, cross-user use, cart mutation, and authorization-denied order persistence.
5. Part 4 must provide a real `OrderAuthorizationService`; placement intentionally remains denied meanwhile.
