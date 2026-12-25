# Twiggy Genie

Twiggy Genie is a responsive, safety-first food-ordering assistant built for the Twiggy Genie competition. It lets customers discover restaurants and menus in natural language while enforcing hard dietary, allergen, budget, and explicit-approval guardrails through a dedicated MCP commerce boundary.

## System Overview

Twiggy Genie is structured as a three-component system backed by Neon PostgreSQL:

1. **Genie Frontend (`genie/`)**: React + TypeScript + Vite responsive web application for conversational discovery, restaurant comparison, menu exploration, cart management, two-step high-value checkout confirmation, internal demo payment, and order tracking.
2. **FastAPI Backend & Genie BFF (`backend/`)**: Handles user authentication (HTTP-only same-site session cookies), persisted conversation state, streaming SSE responses, GroqCloud tool-calling orchestration, deterministic REST cart/comparison/alternative/payment endpoints, and explicit order confirmation.
3. **Streamable HTTP MCP Server (`mcp_server/`)**: Exposes the eight authenticated Twiggy commerce tools over `/mcp`, enforces dietary/allergen/budget rules against the database, and validates expiring order confirmation tokens and elicitation approvals before placing orders.

## Technology Stack

- **Frontend**: React 19 (`^19.3.1`), TypeScript (`~7.1.2`), Vite (`^8.4.5`), Tailwind CSS v4 (`@tailwindcss/vite`), `lucide-react`, `react-markdown`, `remark-gfm`, `rehype-sanitize`.
- **Backend / BFF**: FastAPI (`>=0.115`), Uvicorn, SQLAlchemy 2 (`>=2.0`), Alembic (`>=1.13`), Pydantic Settings, PyJWT (`>=2.9`), HTTPX.
- **MCP Server**: Python MCP SDK (`mcp==2.4.0`) using Streamable HTTP transport at `/mcp`.
- **AI Provider**: GroqCloud Chat Completions (`openai==2.46.0` OpenAI-compatible client, default model `openai/gpt-oss-120b`).
- **Database**: Neon PostgreSQL (`psycopg[binary]>=3.2`), with SQLite supported for local/test fallback.
- **Testing & Linting**: `pytest`, `vitest`, `@testing-library/react`, `oxlint`.

## Architecture Overview

- **Frontend (`genie/src/`)**: Communicates exclusively with same-origin `/api/genie/*` endpoints using `credentials: 'include'`. Never stores auth tokens in `localStorage` and never connects directly to Neon or GroqCloud.
- **FastAPI BFF (`backend/app/api/routes/genie.py`)**: Validates the HTTP-only session cookie, forwards the user's Twiggy JWT to `mcp_server` via `Authorization: Bearer`, streams assistant tokens and sanitized MCP tool activity over SSE, and persists `GenieConversation` and `DemoPaymentSession` state.
- **MCP Server (`mcp_server/app/`)**: Independently verifies the Bearer JWT on every tool call, executes commerce queries and mutations via `backend/app/services/`, and enforces atomic confirmation consumption and elicitation checks on `place_order`.
- **Database (`backend/app/models.py`)**: Stores users, profiles, 120 seeded restaurants, 3,000 dishes, carts, orders, status events, conversations, confirmations, cart idempotency records, and demo payment sessions.

See [ARCHITECTURE.md](ARCHITECTURE.md) for Mermaid diagrams, full SQLAlchemy data model, and engineering trade-offs.

## Local Setup

### Prerequisites

- Python 3.12+
- Node.js 22.12+ and npm
- Neon PostgreSQL connection strings (or local SQLite for offline testing)
- GroqCloud API key (`GROQ_API_KEY`) for live LLM responses

### 1. Environment Configuration

Copy `.env.example` to `.env` at the repository root (if `.env` does not already exist) and populate your local values:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

### 2. Install Backend & MCP Dependencies

```powershell
py -3.12 -m venv .venv-genie
.\.venv-genie\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt -r mcp_server/requirements.txt
```

### 3. Install Frontend Dependencies

```powershell
npm --prefix genie install
```

### 4. Database Migrations & Seed Data

Apply Alembic migrations (current head: `0008_demo_payment_sessions`):

```powershell
Push-Location backend
python -m alembic upgrade head
Pop-Location
```

Seed the bundled catalogue (`twiggy_genie_v1` — idempotent; 120 restaurants, 3,000 dishes, 40 intent samples):

```powershell
python backend/scripts/seed_data.py twiggy_genie_v1
```

### 5. Run Services

Start each service from the repository root in its own terminal with `.venv-genie` active:

```powershell
# Terminal 1: FastAPI Backend & Genie BFF
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload

# Terminal 2: Streamable HTTP MCP Server
python -m uvicorn mcp_server.app.main:app --host 127.0.0.1 --port 8001 --reload

# Terminal 3: Vite Frontend
npm --prefix genie run dev
```

Open `http://localhost:5173` (or `http://localhost:5173/app`). Vite proxies `/api` to `http://127.0.0.1:8000`.

## Environment Variables

See [`.env.example`](.env.example) for the complete template. Never commit `.env` or real secrets.

| Variable | Required | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | Yes | Pooled PostgreSQL (or SQLite) runtime URL |
| `DATABASE_URL_UNPOOLED` | Yes (Neon) | Direct PostgreSQL URL used by Alembic migrations |
| `JWT_SECRET`, `JWT_ALGORITHM` | Yes | Signing secret (32+ chars in production) and algorithm (`HS256`) |
| `JWT_ISSUER`, `JWT_AUDIENCE` | Optional | Optional JWT issuer/audience claims |
| `ACCESS_TOKEN_MINUTES` | Optional | Session/token lifetime in minutes (default `1440`) |
| `CONFIRMATION_TTL_MINUTES` | Optional | Order preview confirmation expiry in minutes (default `10`) |
| `MCP_PUBLIC_URL` | Yes | Streamable HTTP MCP endpoint (`http://127.0.0.1:8001/mcp` locally; HTTPS in production) |
| `MCP_ALLOWED_HOSTS` | Yes | Allowed host patterns for MCP Streamable HTTP |
| `GROQ_API_KEY` | Yes (live AI) | Server-side GroqCloud API key (never exposed to browser) |
| `GROQ_MODEL`, `GROQ_BASE_URL` | Optional | Groq model (`openai/gpt-oss-120b`) and API base URL |
| `GROQ_TIMEOUT_SECONDS`, `GROQ_MAX_RETRIES`, `GROQ_MAX_TOKENS`, `GROQ_MAX_TOOL_ITERATIONS` | Optional | Bounded provider loop and retry limits |
| `GENIE_COOKIE_NAME`, `GENIE_COOKIE_SAMESITE`, `GENIE_COOKIE_SECURE` | Optional | HTTP-only cookie settings (`Secure` forced in production) |
| `GENIE_ALLOWED_ORIGINS` | Yes | Exact comma-separated browser origins allowed for CORS & Origin checks |
| `APP_ENV` | Optional | `development` or `production` |
| `TRAVEL_SPEED_KMH`, `DELIVERY_FEE`, `EVAL_EMAIL_DOMAIN` | Optional | Deterministic ETA, delivery fee, and eval account domain |

## Test Login Instructions

No hardcoded demo credentials are committed to the repository. To test with an isolated account:

1. **Via UI**: Open `http://localhost:5173/app`, click **Create an account**, and register a fresh test email (e.g., `test+<timestamp>@example.com`), password (8+ characters), city, diet (`veg`, `jain`, `eggetarian`, or `nonveg`), optional allergens, and delivery address.
2. **Via Evaluation Endpoint**: Generate an isolated evaluation Bearer token via `POST /api/eval/token` with `{"diet": "veg", "allergens": [], "city": "Delhi", "budget": 400}`.

## Feature Status

| Capability | Status | Notes |
| --- | --- | --- |
| Restaurant discovery | Implemented | City, open status, budget, and profile-filtered MCP `search_restaurants` |
| Dietary & allergen filtering | Implemented | Hard server-side enforcement (`veg`, `jain`, `eggetarian`, `nonveg`, allergens; unknown metadata fails closed) |
| Restaurant comparison | Implemented | Up to 3 restaurants in the same city via `/api/genie/restaurants/compare` |
| Explainable recommendations | Implemented | Evidence-backed `recommendation_reasons` rendered with "Why recommended?" toggle |
| Intelligent alternatives | Implemented | Structured no-result recovery and temporary budget buttons via `/api/genie/alternatives/search` |
| Menu discovery | Implemented | Live compatible dish listing via `get_menu` / `/api/genie/restaurants/{id}/menu` |
| Cart management | Implemented | Natural-language `add_to_cart` via MCP; quantity +/-, remove, and clear via deterministic BFF cart endpoints with `Idempotency-Key` |
| Order preview & approval | Implemented | `preview_order` creates expiring confirmation; explicit UI confirmation required before `place_order` |
| Additional approval above ₹2,000 | Implemented | Orders strictly `> ₹2,000` require a separate second UI approval and second MCP elicitation |
| Internal demo payment | Implemented | `DemoPaymentSession` flow (`/app/payment/demo/:sessionRef`) supporting success, failure, cancellation, expiry, ownership, and idempotent replay |
| Order history & tracking | Implemented | Persisted `Order` and `OrderStatusEvent` timeline via `/api/genie/orders` and `track_order` |
| Order cancellation | Implemented | Eligible cancellation (`PLACED` / `ACCEPTED`) via `cancel_order` / `/api/genie/orders/{id}/cancel` |
| MCP activity visualization | Implemented | Real-time SSE tool traces with status, duration, and sanitized summaries |

## AI Usage Log

- **Provider & Model**: GroqCloud OpenAI-compatible Chat Completions API using `openai/gpt-oss-120b` (configured via `GROQ_MODEL` and `GROQ_BASE_URL`).
- **MCP Tool Calling**: The BFF dynamically discovers tools from `/mcp` and exposes 7 tools to the model (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `track_order`, `cancel_order`), while **withholding `place_order` from the model** so the LLM can never directly place an order.
- **Natural-Language Interpretation**: GroqCloud interprets user cravings, city/budget constraints, and dish-addition requests into structured MCP tool calls.
- **Recommendation Explanations**: Explanations are grounded in structured `recommendation_reasons` computed deterministically from catalog records.
- **Guardrail Enforcement**: Dietary restrictions, allergen exclusions (fail-closed on `allergens_known=False`), prices, cart totals, and confirmation validity are enforced deterministically on the backend/MCP server, not by prompt instructions alone.
- **Human Approval Requirements**: Order placement is triggered only by explicit user confirmation actions in the UI (`POST /api/genie/conversations/{id}/confirm`), with a mandatory second approval for totals above ₹2,000, followed by simulated demo payment completion.

## Tests & Verification

```powershell
# Backend & MCP tests
.\.venv-genie\Scripts\python.exe -m pytest -q backend/tests mcp_server/tests

# Frontend unit tests, lint, and production build
npm --prefix genie test -- --run
npm --prefix genie run lint
npm --prefix genie run build
```
