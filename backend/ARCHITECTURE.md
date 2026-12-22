# Architecture

```mermaid
flowchart TD
  REST[Commerce API client] --> Routes[FastAPI routes]
  MCP[MCP client] --> HTTP[Streamable HTTP MCP server]
  Routes --> Auth[JWT and current-user dependency]
  HTTP --> ToolAuth[Per-tool Twiggy JWT verification]
  Routes --> Services[Business services]
  HTTP --> Services
  Services --> Repositories[SQLAlchemy session and queries]
  Repositories --> DB[(PostgreSQL)]
  Seed[Dataset validation and seed script] --> DB
  DB --> Catalog[Restaurants, dishes and sample intents]
  DB --> Commerce[Users, profiles, carts and orders]
```

## Modules

- `app/api/routes`: HTTP contract, authentication, restaurant search, cart and orders.
- `app/api/deps.py`: bearer token validation and authenticated principal loading.
- `app/services/commerce.py`: dietary and allergen checks, ETA, cart math, and order state simulation.
- `app/models.py`: SQLAlchemy entities and relational constraints.
- `app/core`: runtime settings and password/JWT security.
- `app/db`: SQLAlchemy base, engine, and request scoped sessions.
- `scripts/seed_data.py`: validation and idempotent source data import.
- `migrations`: Alembic schema migration history.

Business checks live in services so future MCP tools can call them without routing through HTTP. Authentication owns resources through `User.id`; client supplied owner identifiers are not accepted. Cart additions are validated before mutation, and order item names and prices are copied as snapshots in a single transaction.

## Data model

```mermaid
erDiagram
  USER ||--|| USER_PROFILE : has
  USER ||--o| CART : owns
  CART ||--o{ CART_ITEM : contains
  RESTAURANT ||--o{ DISH : offers
  DISH ||--o{ CART_ITEM : references
  USER ||--o{ ORDER : places
  RESTAURANT ||--o{ ORDER : fulfills
  ORDER ||--|{ ORDER_ITEM : snapshots
  DISH ||--o{ ORDER_ITEM : source
  ORDER ||--o{ ORDER_STATUS_EVENT : records
```

`OrderConfirmation` stores a hashed one-use token, order snapshot digest, expiry, approval timestamps, and consumption/invalidation state. Placement consumes the row and inserts order snapshots in one database transaction. The REST order endpoint cannot provide explicit MCP approval and therefore cannot place orders.
