# Architecture

Part 1 is a modular monolith: FastAPI routes call reusable catalog and commerce services; SQLAlchemy models and sessions own persistence. The dataset importer validates the actual JSON schema and upserts source identifiers. Source files remain unchanged. Restaurant descriptions are returned as data only and do not drive ranking or mutations.

Production authentication is a Part 2 dependency boundary. The development header adapter is enabled only by explicit settings. Order creation calls `OrderAuthorizationService.authorize(...)`, whose default implementation rejects orders with 503 until Part 4 supplies authorization. MCP adapters should call the service functions, not the database layer.

ETA uses restaurant coordinates and optional delivery coordinates with straight-line Haversine distance, configurable constant travel speed (default 20 km/h), and a 5 minute buffer. Travel can be underestimated because actual roads are not modeled. Prep time is the maximum item prep time (parallel kitchen preparation assumption). This makes no traffic or GPS accuracy claim. If the client provides no location, travel is 0 and only preparation time is returned.

Local schema initialization uses SQLAlchemy `create_all`; deployment-grade migration scripts and concurrency/load testing remain pending. Dataset seeded restaurants' `is_open` flag is used to reject adding items at closed restaurants and previewing closed carts.
