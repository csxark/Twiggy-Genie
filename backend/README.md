# Twiggy Commerce API and shared commerce services

The backend provides the REST API and the shared data and commerce services used by the MCP server. For Streamable HTTP setup and MCP tools, see [mcp_server/README.md](../mcp_server/README.md).

## Requirements and setup

Python 3.12+ is recommended. PostgreSQL 16 is the deployment database; SQLite is supported for local smoke tests.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
docker compose up -d postgres
```

Set a local `POSTGRES_PASSWORD` and unique `JWT_SECRET` in `.env` before deployment. Keep the database URL password in sync. Apply schema migrations and start the API:

```powershell
alembic upgrade head
uvicorn app.main:app --reload
```

Interactive OpenAPI documentation is at `/docs`; health check is `/health`.

## Genie BFF

The React client uses the `/api/genie` routes for cookie-based login/signup, profile lookup, conversations, streamed Groq GPT-OSS chat, and explicit order confirmation. The backend keeps the Twiggy JWT in an HTTP-only cookie, forwards it to MCP for the current user's tool calls, and stores conversation state in `GenieConversation`. Configure `GROQ_API_KEY`, `GROQ_BASE_URL`, `GROQ_MODEL`, `GROQ_TIMEOUT_SECONDS`, `GROQ_MAX_RETRIES`, `GROQ_MAX_TOKENS`, `GROQ_MAX_TOOL_ITERATIONS`, and `MCP_PUBLIC_URL`, and (for production) `GENIE_ALLOWED_ORIGINS`; see the repository [README](../README.md) for the full startup flow.

## Dataset

Place the supplied dataset directory somewhere local. The directory must contain its `README.md` and restaurant, dish, and intent JSON or CSV data files. Review the source README first, validate all IDs and foreign keys, then seed:

```powershell
python scripts/seed_data.py C:\path\to\twiggy_genie_v1 --validate-only
python scripts/seed_data.py C:\path\to\twiggy_genie_v1
```

The loader preserves IDs and source fields, converts JSON-like CSV booleans/allergen arrays and decimal prices, saves sample intents, and skips records already in the database. It refuses invalid references and does not synthesize source data. The supplied README says spice levels are 1–5, but 430 source dishes have a value of 0; the validator reports this discrepancy and preserves the values.

## Authentication and endpoints

Sign up or log in to receive a bearer token. Every cart, order, profile, menu, and restaurant search request requires `Authorization: Bearer <token>`.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/auth/signup` | Create account and profile |
| POST | `/api/auth/login` | Authenticate |
| GET | `/api/auth/me` | Get current profile |
| PATCH | `/api/users/profile` | Update own profile |
| POST | `/api/eval/token` | Create a fresh evaluation user and return `{ "token": "..." }` |
| GET | `/api/restaurants` | Filter and page restaurants |
| GET | `/api/restaurants/{restaurant_id}/menu` | Restaurant status and menu |
| POST | `/api/cart/items` | Add dish and quantity |
| GET | `/api/cart` | Cart summary, pricing, ETA |
| GET | `/api/orders/preview` | Cart pricing and ETA preview before placement |
| PATCH | `/api/cart/items/{item_id}` | Change quantity |
| DELETE | `/api/cart/items/{item_id}` | Remove item |
| DELETE | `/api/cart` | Clear cart |
| POST | `/api/orders` | Reject placement without explicit MCP approval |
| GET | `/api/orders` | List own orders |
| GET | `/api/orders/{order_id}` | Get own order and simulator state |
| POST | `/api/orders/{order_id}/cancel` | Cancel while PLACED or ACCEPTED |

Example evaluation token:

```powershell
curl.exe -X POST http://localhost:8000/api/eval/token -H "Content-Type: application/json" -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Use the returned token as a bearer token in subsequent requests. The evaluation route validates the six supported cities, the four diet values, a positive decimal budget, and normalizes allergen names. Password hashes are never serialized.

Restaurant search accepts `city`, `cuisine`, `min_rating`, `is_open`, `budget`, `vegetarian`, `max_eta`, `sort=rating|price|eta`, `limit`, and `offset`. All filters use persisted restaurant and dish rows.

## Commerce behavior

- Carts contain dishes from one restaurant. A second restaurant is rejected with `MIXED_RESTAURANTS`.
- The profile diet and allergen rules are enforced by the backend on cart insertion. Jain requires a veg dish explicitly marked Jain friendly.
- Money uses `Decimal`/`NUMERIC(10,2)`. Delivery fee defaults to `0.00`; no unspecified tax or discounts are added.
- ETA is minimum dish preparation time plus straight-line Haversine distance divided by configurable `TRAVEL_SPEED_KMH` (default 25 km/h). When coordinates are absent, the fallback is the profile city's city-center coordinate in `app/services/commerce.py`; responses include `location_basis` so the estimate is visible. This is a rough road-delivery estimate.
- The deterministic order simulator advances one stage per elapsed minute when an order is read. Each transition is persisted as an order status event. Cancellation is allowed only in PLACED or ACCEPTED.
- Restaurants and menu descriptions are returned as data only; clients must treat descriptions as untrusted text.
- Order placement requires a short-lived preview confirmation. Confirmations bind user, cart, prices, address, and instructions; cart changes invalidate them. The REST endpoint accepts a confirmation ID but cannot provide the MCP user's explicit approval, so use the MCP `place_order` tool to place an order.
- Orders over ₹2,000 require two separate MCP elicitation approvals. The confirmation is consumed atomically with order insertion.

## Migrations and tests

```powershell
alembic revision --autogenerate -m "describe schema change"
alembic upgrade head
pytest
```

The automated tests use isolated in-memory SQLite and fixture catalog records. Run integration tests against PostgreSQL and the supplied dataset after those external resources are available.

## Limitations

The evaluation-token route is intentionally unauthenticated and creates a new user each call. Email verification, payment, tax/discount policy, restaurant live schedules, road-network routing, and asynchronous dispatch are not implemented. Database connectivity and real dataset ingestion require PostgreSQL and the competition dataset respectively.
