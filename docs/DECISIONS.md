# Architecture Decisions

## D-001: Use a modular monolith for Part 1

- **Status:** Accepted for Part 1.
- **Decision:** Use a versioned FastAPI application with separated models, schemas, repositories, and services, and SQLite locally with PostgreSQL-compatible SQLAlchemy models.
- **Reason:** This matches the project brief and supports reuse by the later MCP server without introducing unnecessary services.
- **Constraint:** Models reflect the actual inspected dataset fields documented in `DATASET_AUDIT.md`.

## D-002: Do not infer the competition dataset schema

- **Status:** Completed for initial model mapping.
- **Decision:** Do not create source-specific import mappings or claim dataset findings until the archive is inspected.
- **Reason:** The brief explicitly prohibits inventing fields and treating expected counts as verified facts.

## D-004: One restaurant per cart

- **Status:** Active.
- **Decision:** Reject adding a dish from another restaurant until the cart is cleared.
- **Reason:** Avoid silently creating a multi-restaurant order and match a single-restaurant delivery order.

## D-005: No invented checkout fees

- **Status:** Active.
- **Decision:** Fees are zero until competition rules define a fee schedule.
- **Reason:** Dataset has no fee data.

## D-006: Explicitly gate order placement

- **Status:** Active.
- **Decision:** `OrderAuthorizationService` rejects by default until Part 4 is integrated.
- **Reason:** Part 1 must not create a fake confirmation or bypass transaction safety.

## D-003: Keep `/api/eval/token` outside Part 1

- **Status:** Active.
- **Decision:** Reserve token issuance/authentication for Part 2; Part 1 should consume a trusted identity dependency.
- **Reason:** Avoid conflicting authentication implementations.
