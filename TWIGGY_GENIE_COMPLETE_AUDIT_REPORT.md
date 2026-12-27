# Twiggy Genie — Complete End-to-End Audit Report

**Audit date:** 2026-12-26  
**Scope:** Local development repository and services only  
**Mode:** Read-only source audit and non-destructive local tests. No application fixes were made during this audit.

## 1. Executive Summary

The local application starts, connects to its seeded SQLite catalog, issues evaluation bearer tokens, discovers restaurants, loads menus, and supports cart quantity changes and removal. The backend test suite passes (23/23), and the frontend builds and lints successfully.

The audit confirmed several issues that should be resolved before treating the project as more than a prototype:

1. **Cart-add response is stale:** the server stores an item but returns an empty cart from the successful POST. The UI consequently says the item was added while still displaying an empty bag until refreshed.
2. **Profile city is not restored after page refresh:** the token remains in session storage, but the React profile resets to an empty city; restaurant discovery then returns mixed-city results.
3. **Application styling is still the Vite starter stylesheet:** the UI classes have no corresponding application styles. The mobile view clips content and controls.
4. **Whitespace-only city values pass API validation.**
5. **Several docs describe the previous X-User-ID authentication and stale runtime/database status.**

No confirmed exploitable vulnerability was identified by the read-only security review. Two deployment-dependent security concerns are listed separately in Section 9; they are not confirmed vulnerabilities. Order placement remains guarded and was not bypassed.

**Assessment: Prototype.** Basic local workflows function, but cart consistency, profile persistence, visual/mobile UX, incomplete identity/order features, and documentation gaps remain.

## 2. Application Architecture

- **Frontend:** React, TypeScript, and Vite. `frontend/src/App.tsx` is a single component managing onboarding and Discover, Assistant, Cart, and Orders panels; there is no route-based navigation.
- **API client:** native `fetch` in `frontend/src/api.ts`, with a configurable `VITE_API_BASE_URL` and local default. API errors are converted to `ApiError`; network failures use a generic connection message.
- **Backend:** FastAPI modular monolith. API routes call SQLAlchemy-backed catalog, identity, and commerce services. A Streamable HTTP MCP application is mounted separately.
- **Persistence:** SQLite in this local run; SQLAlchemy models include restaurants, dishes, carts, cart items, orders, order items, order status history, and order confirmations. Startup calls `Base.metadata.create_all`; migrations are not currently part of the verified startup process.
- **Catalog ingestion:** the existing importer validates source JSON and imports/upserts records. The local database contains 120 restaurants and 3,000 dishes.
- **Authentication:** `/api/eval/token` issues HMAC-signed, expiring bearer tokens with UUID subjects and profile claims. The browser stores its token in `sessionStorage`. There is no registration, password login, logout/revocation, or role system.
- **Commerce:** carts are user-scoped and single-restaurant. Preview is available; actual order creation remains denied by the default safety authorizer until its later integration is supplied.
- **External dependencies:** no live payment, maps, or identity-provider integration was exercised. The MCP SDK is a package dependency; this audit used local services only.
- **Logging/monitoring:** Uvicorn emits server logs. No application metrics, tracing, or deployment monitoring was identified or tested.
- **Error handling:** FastAPI maps validation, HTTP, and commerce errors to JSON. Frontend errors appear in a status message; normal API errors are not silently represented as successful responses.

## 3. Project Structure

Relevant tracked areas:

- `backend/app/api/`: FastAPI routes and authentication dependencies.
- `backend/app/core/`: Pydantic settings.
- `backend/app/database/`: SQLAlchemy base and session.
- `backend/app/models/`: catalog and commerce tables.
- `backend/app/services/`: catalog, identity, and commerce logic.
- `backend/scripts/`: dataset importer.
- `backend/tests/`: API, importer, identity, commerce, and MCP tests.
- `frontend/src/`: app, API client, types, and styles.
- `docs/`: architecture, API contract, database schema, dataset audit, and decisions.
- `twiggy_genie_v1/`: source JSON/CSV dataset; no source dataset file was changed.
- `data/import_report.json`: reports 120/120 restaurants and 3,000/3,000 dishes imported, with no rejected records.

At audit start, `git status --short` showed existing uncommitted changes in `backend/app/main.py` and `backend/.env.example`, plus an already-untracked `frontend/` directory. Those source/worktree changes predate this audit; no application source file was modified during this audit. The requested report is the only new deliverable. The local `backend/.env` was not read or modified, and no secret values were included in this report.

## 4. Backend API Test Results

The OpenAPI document exposes **17 REST method/path operations across 14 paths**. Existing route behavior and representative valid, invalid, missing-auth, and invalid-ID cases were exercised. `R001` and `D0001` below are existing catalog records, not invented API fields.

| Method and path | Auth | Expected | Observed | Result / notes |
|---|---|---|---|---|
| `GET /health` | None | 200 status object | 200, `{"status":"ok"}` | PASS |
| `POST /api/eval/token` | None | Valid profile returns token; invalid profile is 422 | Valid: 200. Missing fields, wrong types, blank city, negative budget, and unsupported diet: 422 | PASS with whitespace-city defect below |
| `GET /api/v1/restaurants` | None | Page of catalog records; invalid query is 422 | 200; `limit=0`: 422; unknown city: 200 with empty results | PASS |
| `GET /api/v1/restaurants/{restaurant_id}` | None | Record or 404 | `R001`: 200; nonexistent ID: 404 | PASS |
| `GET /api/v1/restaurants/{restaurant_id}/menu` | None | Menu or 404 | `R001`: 200, 25 dishes; nonexistent restaurant: 404 | PASS |
| `GET /api/v1/dishes` | None | Dish page | 200 | PASS |
| `GET /api/v1/dishes/{dish_id}` | None | Dish or 404 | `D0001`: 200; nonexistent ID: 404 | PASS |
| `GET /api/v1/cart` | Bearer | Cart or 401 | No auth: 401; valid bearer: 200 | PASS; cart response after item add is stale (F-001) |
| `DELETE /api/v1/cart` | Bearer | Cleared cart or 401 | No auth: 401; valid test bearer: 200 | PASS |
| `POST /api/v1/cart/items` | Bearer | Updated cart or 401/validation error | No auth: 401; valid item add: 200, but returned cart is empty while a subsequent GET contains the item | FAIL — F-001 |
| `PATCH /api/v1/cart/items/{dish_id}` | Bearer | Updated quantity or 401/404/422 | No auth: 401; UI quantity update: 200, 1 → 2 and subtotal ₹343 → ₹686 | PASS |
| `DELETE /api/v1/cart/items/{dish_id}` | Bearer | Updated cart or 401 | No auth: 401; UI remove: 200 | PASS |
| `GET /api/v1/orders` | Bearer | User-scoped order list or 401 | No auth: 401; valid bearer: 200, empty list | PASS |
| `POST /api/v1/orders/preview` | Bearer | Preview, or expected empty-cart/validation/auth error | No auth: 401; `{}` body: 422; no body with authenticated empty cart: 409 `Cart is empty.` | PASS |
| `POST /api/v1/orders` | Bearer | Guarded creation; invalid confirmation rejected | No auth: 401; fake confirmation: 409. Default-deny authorization is covered by tests, returning 503 with a valid confirmation | PASS for guard; live placement intentionally not attempted |
| `GET /api/v1/orders/{order_id}` | Bearer | Owner-scoped order or 404/401 | No auth: 401; nonexistent ID: 404 | PASS |
| `POST /api/v1/orders/{order_id}/cancel` | Bearer | Owner-scoped cancellation or 404/401 | No auth: 401; nonexistent ID: 404 | PASS |

`PUT /api/v1/restaurants` returned 405. Invalid and unknown-resource cases returned the expected validation/not-found statuses. The full automated suite also exercises dish filters, cart constraints, order state transitions, and confirmation rules.

## 5. Authentication and Authorization Results

- Valid onboarding profile produced an opaque bearer token; its value was never printed or included in this report.
- Missing, malformed, and correctly signed but expired bearer tokens returned 401.
- Missing authentication returned 401 on all protected cart/order route shapes tested.
- The test suite verifies that two freshly issued identities do not share carts and that `X-User-ID` is not accepted as authentication.
- Tests cover confirmation ownership, expiry, replay, cart snapshot changes, concurrent single-use consumption, and default-deny order authorization.
- Token profile validation rejects missing fields, wrong types, empty city, negative budget, and unknown diet values.
- **Confirmed validation gap:** a city consisting only of spaces is accepted with HTTP 200. The UI later trims the city and omits the filter.
- There is no account registration/password login/logout or token revocation. These are absent features, not tested as implemented features.
- Role-based access control is not implemented.
- No production authentication provider, TLS termination, reverse proxy, or deployment environment was available; no security certification is implied.

## 6. Frontend End-to-End Test Results

Browser automation exercised the local Vite application and real backend:

| Flow | Result |
|---|---|
| Startup and initial render | PASS; React rendered onboarding/discovery; assets loaded; no console errors or failed requests during normal flows |
| Valid onboarding | PASS; empty required city was blocked by browser validation; Bengaluru onboarding returned 200, stored a session token, and loaded catalog data |
| Restaurant discovery | PASS; `Dosa` search returned 16 results; empty search returned catalog results; unavailable search displayed the empty state |
| Refresh/profile continuity | FAIL — F-002; after onboarding in Bengaluru and reloading, greeting says “your city”, the request omits `city`, and 50 mixed-city restaurants are shown |
| Restaurant/menu | PASS; opening `Chaat Hub 1` loaded 25 real menu items and displayed prices/allergen text |
| Cart add | FAIL — F-001; POST returned 200 but the UI showed `Bag 0` and empty state until explicit Refresh |
| Cart update/remove | PASS after Refresh; quantity 1 → 2 → 1 updated subtotal ₹343 → ₹686 → ₹343; removal returned 200 and empty state |
| Cart persistence | PASS; a non-empty cart restored after page reload; audit-created item was removed afterward |
| Orders/navigation | PASS for available views; orders list was empty and returned 200; Assistant search issued a real catalog query; panels retain the same URL (no router/history routes) |
| Desktop/mobile | FAIL — UI-001; at 1280px and 390px viewport, app-specific CSS selectors are missing. Mobile screenshot showed clipped heading/search/menu content and default browser controls |

No checkout/order was placed. The only cart row/item created for the audit was removed; final cart/order tables were empty. No production or customer data was used.

## 7. Database Integrity Results

Read-only inspection of `backend/twiggy.db` and the application SQLAlchemy connection found:

| Check | Result |
|---|---|
| Restaurants / dishes | 120 / 3,000 |
| Distinct restaurant/dish IDs | 120 / 3,000 |
| Dish rows without a restaurant | 0 |
| Dishes per restaurant | Min 25, max 25 |
| `PRAGMA foreign_key_check` | 0 violations |
| SQLAlchemy SQLite `foreign_keys` pragma | Enabled (`1`) |
| Orders/order items/order history/confirmations after audit cleanup | 0 / 0 / 0 / 0 |
| Carts/cart items after audit cleanup | 0 / 0 |
| Import report | 120/120 restaurants, 3,000/3,000 dishes, no rejected rows |

The dataset’s unknown allergen values are represented in SQLite as JSON `null` (875 rows), which the ORM returns as Python `None`; they are not asserted to be allergen-free. The DB checks were read-only except for adding/removing a uniquely isolated audit cart item and deleting the resulting empty audit cart row. The original source dataset was not modified.

The schema has primary keys, foreign keys, checks, and unique constraints in the SQLAlchemy models. Local startup uses `create_all`; no migration/upgrade/recovery workflow was tested. The docs/status files omit the `order_confirmations` table and retain older empty-database claims.

## 8. CORS and Integration Results

Both permitted origins were tested with preflight requests for GET, POST, PATCH, and DELETE, requesting `Content-Type` and `Authorization`:

| Origin | Methods tested | Preflight | Origin echo | Credentials |
|---|---|---:|---|---|
| `http://localhost:5173` | GET/POST/PATCH/DELETE | 200 | Exact origin | true |
| `http://127.0.0.1:5173` | GET/POST/PATCH/DELETE | 200 | Exact origin | true |
| `https://untrusted.invalid` | POST | 400 | No allow-origin header | not granted |

No wildcard origin is used. Browser frontend requests to token, cart, restaurant, and menu endpoints succeeded with HTTP 200 during normal flows. The CORS setup was left unchanged during this audit.

## 9. Security Findings

The security review found **no confirmed exploitable vulnerability** in the reviewed local code. The following are conditional deployment concerns, not confirmed vulnerabilities:

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | 🟡 MEDIUM | `backend/app/api/routes.py`; `backend/app/services/identity.py` | 18-21; 20-32 | The evaluation token endpoint permits anonymous clients to mint UUID identities. This is evaluation-oriented locally, and order placement defaults to denial; impact depends on exposing it as a public service without additional policy/rate controls. | 7/10 |
| 2 | 🟡 MEDIUM | `backend/app/mcp_server.py` | 36-44 | MCP issuer/resource URLs are loopback-specific and resource validation is disabled. Appropriate for this local run, but may be unsuitable behind a public host/proxy without deployment-specific configuration. | 6/10 |

Additional controls observed by the review: user-scoped cart/order queries, HMAC-signed expiring tokens, owner-bound single-use confirmations, default-deny order placement, parameterized SQLAlchemy queries, explicit local CORS origins, and React text rendering without an unsafe HTML sink.

Safe static review only was done for injection/XSS; no active exploit payloads were run. No dependency advisory scan or production deployment review was performed. This is not a security certification.

## 10. Performance Measurements

Local-only, low-volume timings (three sequential samples per backend endpoint; no load test):

| Request | Observed range |
|---|---:|
| `/health` | 3.9–32.8 ms |
| Restaurant query, limit 50, Bengaluru | 6.1–18.3 ms |
| Menu for `R001` | 6.7–9.0 ms |
| Dish page, limit 100 | 10.1–37.1 ms |
| Browser authenticated cart GET | 36.7 ms (single browser sample) |
| Browser restaurant/menu GET | 11.4 / 11.3 ms (single browser samples) |
| Browser navigation | DOMContentLoaded 110.5 ms; load event 163.5 ms; 24 resource entries |

These are local development observations, not production benchmarks or guarantees. No load/concurrency benchmark, database-outage simulation, backend-offline UI test, or large-response stress test was run.

## 11. UI and Accessibility Findings

- Functional controls are semantic buttons; onboarding fields have labels; search fields have accessible labels; dish-add buttons have item-specific `aria-label`s; notices use `role="status"`.
- Native required-field validation blocked an empty city submission.
- No application stylesheet rules were found for the main app class names (`app-shell`, `topbar`, `restaurant-grid`, `dish-grid`, etc.); `App.css` still contains Vite starter selectors. This leaves controls and layout largely unstyled and causes mobile clipping.
- The document title is still `frontend`.
- Restaurant tiles are text/cover blocks; restaurant image loading and image alt text are not implemented. Dish detail is shown as menu-card data, not a separate detail view.
- There is no client-side router; panel navigation does not create meaningful browser-history entries.
- Focus/keyboard and labels were spot-checked through browser semantics. Contrast ratios, screen-reader behavior, and automated WCAG scanning were **not tested**.

## 12. Automated Test Results

Commands executed:

```powershell
# from backend/
python -m pytest tests -q

# from frontend/
npm.cmd run build
npm.cmd run lint
```

| Check | Result |
|---|---|
| Backend pytest | **23 passed**, 0 failed, 0 skipped; 1 Starlette/httpx deprecation warning |
| Frontend build | PASS (`tsc -b` and Vite production build) |
| Frontend lint | PASS (Oxlint; no diagnostics) |
| Frontend project test script | Not present; no frontend unit/E2E test runner configured |
| Browser E2E | Manual/integrated browser automation executed for onboarding, search, menu, cart, refresh, and navigation; no committed E2E suite exists |

Relevant existing backend tests include token validation/isolation, invalid bearers, restaurant/dish search, allergen filtering, cart decimal totals and constraints, preview/ETA, order transitions/owner scope, confirmation expiry/replay/concurrency, MCP authentication/discovery, and importer idempotency/validation.

## 13. Confirmed Bugs

### BUG-001 — Successful cart add returns a stale empty cart

- **Severity:** Medium
- **Affected files:** `backend/app/services/commerce.py:61-84`; `backend/app/api/routes.py:79-88`; UI consumer `frontend/src/App.tsx:59`
- **Description:** A successful cart-item POST persists the item but serializes a stale, already-loaded ORM `Cart.items` relationship in the response.
- **Reproduction:** With a valid bearer, add `D0001` from `R001`. The POST returns HTTP 200 with `items: []`, subtotal/total `0.00`; a subsequent GET using the same bearer returns one `D0001` item at quantity 1. The UI shows “added” but `Bag 0`/empty cart until Refresh.
- **Expected:** POST response contains the updated cart; UI immediately shows quantity 1 and the correct total.
- **Actual:** Mutation is persisted, but the returned snapshot is stale; explicit refresh repairs the display.
- **Evidence:** Captured browser POST response had `responseItems=0`, `responseTotal="0.00"`; subsequent GET had one item; refresh showed it. The service flushes a new `CartItem` and calls `get_cart` again while the identity-mapped relationship may still be loaded.
- **Recommended fix:** Return a freshly refreshed cart view or update/expire the loaded relationship after insertion; add a regression test asserting POST response equals subsequent GET. No fix was made during this audit.

### BUG-002 — Onboarding city preference is lost after refresh

- **Severity:** Medium
- **Affected file:** `frontend/src/App.tsx:7,11,36-57`
- **Description:** The token is saved in `sessionStorage`, but profile state initializes to an empty city on each page load and is not restored from storage/token claims.
- **Reproduction:** Complete onboarding with Bengaluru, reload, observe the greeting and restaurant request.
- **Expected:** Bengaluru remains the active profile/filter.
- **Actual:** Greeting says “your city”; restaurant request omits `city` and returns 50 mixed-city places.
- **Evidence:** Observed request `.../restaurants?limit=50&sort_by=rating&descending=true&budget=500` after reload and 50 mixed-city results; before reload it included `city=Bengaluru`.
- **Recommended fix:** Persist and restore the profile consistently with the session token, or hydrate validated profile claims; add a refresh E2E test. No fix was made.

### BUG-003 — Whitespace-only city passes token profile validation

- **Severity:** Low
- **Affected file:** `backend/app/schemas.py:8-12`
- **Description:** `min_length=1` accepts a string containing only spaces.
- **Reproduction:** POST a valid profile with `"city":"   "`.
- **Expected:** 422 validation error for a blank-after-trimming city.
- **Actual:** HTTP 200 and a token; frontend search later trims the city and omits the location filter.
- **Evidence:** Local request matrix returned 200 for whitespace city, 422 for `""`.
- **Recommended fix:** Strip and reject blank city values at schema validation; add tests for whitespace-only input. No fix was made.

### BUG-004 — App-specific responsive styling is absent

- **Severity:** Medium (UX)
- **Affected files:** `frontend/src/App.css:1-160`; `frontend/src/App.tsx:64-73`; `frontend/index.html:7`
- **Description:** App renders many named classes, but App.css contains Vite starter `.counter`/`.hero` styles rather than matching application selectors. The document title is still `frontend`.
- **Reproduction:** Open at a 390px viewport; inspect the app screenshot and computed styles.
- **Expected:** Styled navigation/cards/forms with responsive layout and a product title.
- **Actual:** Main classes use default block/browser rendering; mobile heading/search/menu content clips. At 390px the app shell is 374px wide and screenshot content is visibly cut.
- **Evidence:** Computed `.app-shell` and `.dish-grid` display `block`; `.restaurant-grid` style class is absent; screenshot showed clipped heading and controls.
- **Recommended fix:** Replace the starter stylesheet with application styles and add responsive viewport checks; set a meaningful page title. No fix was made.

### DOC-001 — Setup, API, and status documentation is stale or contradictory

- **Severity:** Low
- **Affected files:** `README.md:17`; `docs/API_CONTRACT.md:3,39`; `PROJECT_STATUS.md:44,57,63,70-72`; `docs/DATABASE_SCHEMA.md`
- **Description:** README says commerce accepts `X-User-ID`, while runtime requires bearer tokens; the API contract says X-User-ID is not trusted but its example uses only that header. Status docs claim Python/tests are unavailable and the DB is empty, contradicted by this audit. Database docs/status omit `order_confirmations`.
- **Expected:** Setup/auth instructions and status reflect current code and database.
- **Actual:** A documented X-User-ID-only request receives 401; this audit ran 23 tests and observed 120 restaurants/3,000 dishes.
- **Recommended fix:** Update setup/auth examples, database table list, and status/handoff verification notes after approval. No docs were modified during this audit.

## 14. Incomplete or Missing Features

- Real user registration/login/logout and token revocation; current onboarding mints anonymous evaluation identities.
- Actual order placement is intentionally blocked by the default authorization service; no payment/order provider is present.
- No restaurant image URLs or image loading; tile covers are text-only.
- No separate dish-detail view, role system, or router/browser-history navigation.
- The “Genie assistant” is a catalog text-search panel, not a connected conversational AI assistant.
- No frontend test runner or maintained browser E2E suite.
- No Alembic migration workflow, production monitoring, or tested backup/recovery procedure.
- Filtering UI is limited; backend has more query parameters than the UI exposes.

## 15. Risk Assessment

- **Functional:** Medium. Cart POST response mismatch can make a successful item appear absent; profile location is lost on reload.
- **UX/mobile:** Medium. Default template styling and clipping materially reduce usability.
- **Authentication:** Local bearer validation and user-scoping tests pass; public anonymous token minting is evaluation-oriented and requires deployment policy/rate control before public exposure.
- **Ordering:** Safely incomplete; default guard denies actual placement. Do not bypass it.
- **Data:** Low in this local dataset snapshot; counts, references, and FK checks were clean. Migration and recovery risks remain untested.
- **Security:** No confirmed exploitable issue in reviewed local code; two conditional deployment concerns are listed in Section 9. No production review or dependency advisory scan was performed.

## 16. Recommended Fixes — Ordered by Priority

1. Fix cart mutation responses and add a focused test that compares POST response with subsequent GET.
2. Persist/restore the onboarding profile and test reload behavior.
3. Replace starter styles, fix mobile layout, and update the browser title.
4. Reject whitespace-only city values with schema validation tests.
5. Correct README/API/database/status documentation, including bearer auth and current verification state.
6. Before public deployment, decide whether evaluation token minting is permitted, add appropriate abuse controls, and configure MCP resource/issuer URLs and validation for the actual host.
7. Add migration, monitoring, dependency scanning, accessibility, and frontend E2E processes before release.

## 17. Files That Need Modification

No fixes were applied. Likely files for an approved follow-up:

- `backend/app/services/commerce.py` — BUG-001 response refresh.
- `backend/tests/test_api.py` or `backend/tests/test_part2.py` — regression cases for add response and profile validation.
- `backend/app/schemas.py` — BUG-003 whitespace validation.
- `frontend/src/App.tsx` — BUG-002 profile restore and cart UI state.
- `frontend/src/App.css`, `frontend/src/index.css`, `frontend/index.html` — BUG-004 styling/title.
- `README.md`, `docs/API_CONTRACT.md`, `docs/DATABASE_SCHEMA.md`, `PROJECT_STATUS.md`, `HANDOFF.md` — DOC-001 updates.
- Deployment-specific MCP/token configuration only if a public deployment target is defined.

## 18. Tests That Could Not Be Performed

- Production login/logout, password handling, role authorization, TLS/proxy configuration, and real deployment behavior: those systems are not present locally.
- Real order creation/payment: intentionally not attempted; default authorization guard is expected to deny.
- Backend-down/database-down UI behavior: not simulated to avoid disrupting the running local services.
- High-volume load/concurrency and large-response stress testing: not run.
- Dependency vulnerability scan: no local scanner/advisory database was used; no external service was sent project data.
- Active SQL injection/XSS payload testing: not performed; only safe static review and ordinary validation cases.
- Full screen-reader, contrast-ratio, and automated WCAG checks: not performed.
- Complete request fuzzing across every boundary value: not performed; representative invalid/boundary cases and all route methods were checked.

## 19. Overall Application Readiness Assessment

**Classification: Prototype — basic functionality works, but significant gaps remain.**

| Area | Score / 10 | Basis |
|---|---:|---|
| Frontend quality | 4 | TypeScript/build/lint pass and key flows render, but styling is starter CSS and cart/profile state issues remain |
| Backend quality | 7 | Modular services, validation, and 23 passing tests; cart POST response is stale and migrations are absent |
| API reliability | 6 | Representative endpoints/statuses pass; cart mutation response is inconsistent and order creation is intentionally unavailable |
| Authentication | 7 | Signed expiring bearer tokens, user-scoped tests, invalid/expired rejection; no real accounts/logout/revocation |
| Database integrity | 8 | 120/3,000 seeded rows, 0 orphan dishes/FK violations, constraints present; migrations/recovery untested |
| Security | 6 | No confirmed exploit in local review; deployment token/MCP concerns, rate limiting, and dependency scan remain unresolved |
| Performance | 6 | Local samples are responsive, but no load or production benchmark |
| User experience | 4 | Core catalog/cart controls work, but refresh loses location and styling/mobile layout is poor |
| Test coverage | 5 | 23 backend tests and manual browser checks; no frontend unit/E2E suite |
| Overall engineering quality | 6 | Good local backend foundation, with confirmed workflow/UX defects and incomplete release infrastructure |

These scores describe only the tested local scope and are not a production-readiness or security certification.
