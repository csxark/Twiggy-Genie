# Twiggy Genie Architecture

## System Architecture Diagram

```mermaid
flowchart LR
  User[Customer Browser] -->|HTTP-only Cookie /api/genie/*| UI[React + TypeScript + Vite]
  UI -->|Same-origin API & SSE| BFF[FastAPI + Genie BFF]
  BFF -->|Chat Completions + Tool Schemas| Groq[GroqCloud openai/gpt-oss-120b]
  Groq -->|Tool Calls| BFF
  BFF -->|Streamable HTTP + Bearer JWT /mcp| MCP[Streamable HTTP MCP Server]
  MCP -->|Commerce & Confirmation Services| Services[Backend Commerce & Confirmation]
  Services -->|SQLAlchemy + psycopg| DB[(Neon PostgreSQL)]
  BFF -->|Conversations, Cart, Demo Payment, Orders| DB
```

## Request, Auth & Trust Boundaries

- **Browser ↔ BFF**: Authentication uses a signed Twiggy JWT stored in an `HttpOnly`, `SameSite=Lax` (`Secure` in production) cookie (`twiggy_genie_session`) scoped to `/api/genie`. All mutating BFF routes enforce `Origin` validation against `GENIE_ALLOWED_ORIGINS`.
- **BFF ↔ GroqCloud**: The BFF runs the bounded tool-calling loop (`GROQ_MAX_TOOL_ITERATIONS=8`), passes the 7 non-placement MCP tool schemas, and streams SSE `token`, `tool`, `order_preview`, `error`, and `done` events to the browser. `place_order` is withheld from the model.
- **BFF ↔ MCP Server**: The BFF forwards the authenticated user's JWT as `Authorization: Bearer <token>` over Streamable HTTP to `/mcp`. The MCP server independently verifies the JWT and resolves the active user from the database on every tool call.
- **Database Connectivity**: FastAPI and MCP share the same SQLAlchemy models and Neon PostgreSQL database (`DATABASE_URL` pooled for runtime; `DATABASE_URL_UNPOOLED` direct for Alembic migrations). `/health` checks process liveness; `/ready` runs `SELECT 1`.

## Checkout, High-Value Approval, Demo Payment & Tracking Flow

```mermaid
sequenceDiagram
  actor User
  participant UI as React UI
  participant BFF as FastAPI BFF
  participant MCP as MCP Server (/mcp)
  participant DB as Neon PostgreSQL

  User->>UI: Click Preview Order
  UI->>BFF: POST /api/genie/conversations/{id}/preview
  BFF->>MCP: preview_order(delivery_address)
  MCP->>DB: Create OrderConfirmation (hashed token, snapshot_hash, expires_at)
  MCP-->>BFF: Preview + confirmation_id
  BFF->>DB: Save pending_confirmation on GenieConversation
  BFF-->>UI: Safe preview (confirmation_id omitted)

  User->>UI: Explicit Approval (stage: initial)
  UI->>BFF: POST /api/genie/conversations/{id}/confirm
  alt Total > ₹2,000
    BFF-->>UI: needs_additional_approval = true
    User->>UI: Second Explicit Approval (stage: additional)
    UI->>BFF: POST /api/genie/conversations/{id}/confirm
  end
  BFF->>DB: Create DemoPaymentSession (status=created, bound to confirmation_token_hash & amount)
  BFF-->>UI: payment_session.session_ref

  User->>UI: Simulate Successful Payment
  UI->>BFF: POST /api/genie/payments/demo/{session_ref}/success
  BFF->>DB: Atomic claim (created -> pending)
  BFF->>MCP: place_order(confirmation_id) + elicitation callbacks
  MCP->>DB: Verify owner, expiry, snapshot, approvals; consume confirmation; create Order + OrderStatusEvent; clear Cart
  MCP-->>BFF: Order created
  BFF->>DB: Mark DemoPaymentSession succeeded + order_id; clear pending_confirmation
  BFF-->>UI: Order + cleared Cart

  User->>UI: Open My Orders (/app/orders)
  UI->>BFF: GET /api/genie/orders/{id}
  BFF->>MCP: track_order(order_id)
  MCP->>DB: Advance deterministic status stages & return OrderStatusEvent history
  BFF-->>UI: Order details & timeline
```

## Data Model (SQLAlchemy)

All persistence models live in [`backend/app/models.py`](backend/app/models.py) and are managed by Alembic migrations through `0008_demo_payment_sessions`:

| Model | Table | Key Columns & Purpose | Relationships |
| --- | --- | --- | --- |
| `User` | `users` | `id`, `email` (unique), `password_hash`, `is_active`, `created_at` | 1:1 `UserProfile`, 1:1 `Cart`, 1:N `Order` |
| `UserProfile` | `user_profiles` | `user_id` (PK/FK), `name`, `delivery_address`, `delivery_lat/lng`, `diet`, `allergens` (JSON), `default_budget`, `city` | Belongs to `User` |
| `Restaurant` | `restaurants` | `id` (PK), `name`, `city`, `cuisine`, `description`, `lat/lng`, `rating`, `open_hours`, `is_open`, `price_band` | 1:N `Dish` |
| `Dish` | `dishes` | `id` (PK), `restaurant_id` (FK), `name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens` (JSON), `allergens_known`, `price`, `prep_minutes`, `rating` | Belongs to `Restaurant` |
| `Cart` | `carts` | `id`, `user_id` (unique FK), `created_at`, `updated_at` | Belongs to `User`, 1:N `CartItem` |
| `CartItem` | `cart_items` | `id`, `cart_id` (FK), `dish_id` (FK), `quantity` (`> 0`, unique `(cart_id, dish_id)`) | Belongs to `Cart` and `Dish` |
| `Order` | `orders` | `id`, `user_id` (FK), `status`, `restaurant_id` (FK), `item_subtotal`, `delivery_fee`, `total`, `delivery_address`, `eta_minutes`, `prep_minutes`, `travel_minutes`, `created_at` | Belongs to `User`, 1:N `OrderItem`, 1:N `OrderStatusEvent` |
| `OrderItem` | `order_items` | `id`, `order_id` (FK), `dish_id` (FK), `dish_name`, `unit_price`, `quantity`, `subtotal` | Belongs to `Order` |
| `OrderStatusEvent` | `order_status_events` | `id`, `order_id` (FK), `status`, `created_at`, `details` | Belongs to `Order` |
| `OrderConfirmation` | `order_confirmations` | `id`, `token_hash` (unique), `user_id`, `cart_id`, `snapshot_hash`, `total`, `delivery_address`, `expires_at`, `approved_at`, `high_value_approved_at`, `consumed_at`, `invalidated_at` | Bound to `User` and `Cart` |
| `GenieConversation` | `genie_conversations` | `id` (UUID), `user_id` (FK), `title`, `messages` (JSON), `tool_calls` (JSON), `ordering_context` (JSON), `provider_history` (JSON), `pending_confirmation` (JSON), `created_at`, `updated_at` | Belongs to `User` |
| `CartMutationIdempotency` | `cart_mutation_idempotency` | `id`, `user_id` (FK), `request_key`, `payload_hash`, `response_json` (JSON), `created_at` (unique `(user_id, request_key)`) | Scoped to `User` |
| `DemoPaymentSession` | `demo_payment_sessions` | `id`, `session_ref` (unique), `user_id` (FK), `conversation_id` (FK), `confirmation_token_hash`, `cart_id` (FK), `amount`, `currency`, `status`, `order_id` (FK), `expires_at`, `created_at`, `updated_at` | Bound to `User`, `GenieConversation`, `Cart`, optional `Order` |

## Engineering Trade-offs

- **Why MCP is used**: Separating commerce tools into an authenticated Streamable HTTP MCP server (`/mcp`) enforces a clean protocol boundary where every read/write is authenticated per-call and `place_order` is withheld from the LLM.
- **Why the BFF exists**: The FastAPI BFF keeps `GROQ_API_KEY` and `confirmation_id` server-side, converts Bearer JWTs into `HttpOnly` same-site cookies for the browser, and manages SSE streaming and deterministic UI endpoints (cart edits, comparisons, alternatives, demo payments).
- **Why database validation is authoritative**: Catalog descriptions and LLM responses are untrusted. Prices, restaurant open status, city scoping, dietary eligibility, and allergen exclusions are recomputed from PostgreSQL on every cart, comparison, preview, and placement operation.
- **Why order confirmation IDs are enforced**: `OrderConfirmation` stores a SHA-256 `token_hash`, `snapshot_hash` of the exact cart/price/address, expiration, and single-use `consumed_at`. Any cart mutation invalidates pending confirmations, preventing stale checkouts or price-drift placement. Orders `> ₹2,000` enforce a separate second approval (`high_value_approved_at`) both in the BFF and via MCP elicitation.
- **Why demo payments are simulated**: `DemoPaymentSession` models realistic payment states (`created`, `pending`, `succeeded`, `failed`, `cancelled`, `expired`), atomic status transitions, ownership checks, and replay idempotency without integrating an external payment processor or charging real money.
- **Why dietary and allergen checks fail closed**: `Dish.allergens_known` defaults to `False`; if a dish's allergen metadata is unknown or incompatible with the user's `diet`/`allergens`, commerce services reject it rather than assuming safety.
- **How idempotency protects cart and payment mutations**: `CartMutationIdempotency` deduplicates `POST /api/genie/cart/items` by `(user_id, Idempotency-Key)` and rejects payload mismatches with `409`. `DemoPaymentSession` uses an atomic `UPDATE ... WHERE status = 'created'` claim so concurrent or repeated `/success` calls create at most one `Order`.
- **Simulated vs externally integrated**:
  - *Externally integrated*: Neon PostgreSQL (persisted catalog, users, carts, conversations, confirmations, payments, orders) and GroqCloud (`openai/gpt-oss-120b` for NLU and tool selection).
  - *Simulated*: Internal demo payment gateway (`DemoPaymentSession`) and deterministic time-based order progression (`advance_order` in `backend/app/services/commerce.py`).
