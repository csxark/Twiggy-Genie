# Twiggy Genie

Twiggy Genie is a responsive food-ordering chat app. React and Vite provide the UI; the existing FastAPI backend is the same-origin backend-for-frontend (BFF), Groq GPT-OSS handles conversation and tool selection, and all restaurant/cart/order operations go through the existing authenticated MCP server.

## Local setup

Use Python 3.12+, Node 22.12+ and npm. From the repository root:

```powershell
py -3.12 -m venv .venv-genie
.\.venv-genie\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt -r mcp_server/requirements.txt
npm --prefix genie install
Copy-Item .env.example .env
```

Edit `.env` and set a strong `JWT_SECRET`, a `DATABASE_URL` used by every service, and `GROQ_API_KEY`. Configure `GROQ_BASE_URL`, `GROQ_TIMEOUT_SECONDS`, `GROQ_MAX_RETRIES`, `GROQ_MAX_TOKENS`, and `GROQ_MAX_TOOL_ITERATIONS` as needed; defaults are listed in `.env.example`. For local SQLite, use `DATABASE_URL=sqlite:///./twiggy.db`. For PostgreSQL, use the same database URL in the API and MCP processes. `GROQ_MODEL` defaults to `openai/gpt-oss-120b`; `MCP_PUBLIC_URL` defaults to `http://127.0.0.1:8001/mcp`. The key stays in the backend environment and is never sent to the browser.

Apply the current schema:

```powershell
python -m alembic -c backend/alembic.ini upgrade head
```

If you have the supplied catalog dataset, seed it with `python backend/scripts/seed_data.py C:\path\to\twiggy_genie_v1` after migration.

Run each service from the repository root in its own terminal, with `.venv-genie` active:

```powershell
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

```powershell
python -m uvicorn mcp_server.app.main:app --host 127.0.0.1 --port 8001 --reload
```

```powershell
npm --prefix genie run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to FastAPI on port 8000. Production can serve the Vite `genie/dist` assets from the same HTTPS origin as the API; set `APP_ENV=production`, use HTTPS for `MCP_PUBLIC_URL`, and set `GENIE_ALLOWED_ORIGINS` to the exact public app origin.

### Environment variables

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Shared Twiggy commerce and conversation database |
| `JWT_SECRET`, `JWT_ALGORITHM`, optional `JWT_ISSUER`, `JWT_AUDIENCE` | Existing Twiggy identity tokens |
| `GROQ_API_KEY` | Server-side Groq GPT-OSS Developer API key |
| `GROQ_MODEL` | Groq model ID, default `openai/gpt-oss-120b` |
| `GROQ_BASE_URL` | OpenAI-compatible Groq API URL |
| `GROQ_TIMEOUT_SECONDS`, `GROQ_MAX_RETRIES`, `GROQ_MAX_TOKENS`, `GROQ_MAX_TOOL_ITERATIONS` | Provider timeout and bounded agent loop settings |
| `MCP_PUBLIC_URL` | Existing Streamable HTTP MCP endpoint |
| `GENIE_COOKIE_NAME` | HTTP-only browser session cookie name |
| `GENIE_ALLOWED_ORIGINS` | Exact browser origins allowed for cookie-authenticated writes |
| `APP_ENV` | Set to `production` to enable secure cookies and require HTTPS MCP URL |

## Sign in and profile

Create an account or sign in in the Genie UI. Signup can save diet, allergens, city, budget, and delivery address. The BFF sets the Twiggy JWT as an HTTP-only, same-site cookie; JavaScript cannot read it. The BFF authenticates the cookie, then sends the token only in the `Authorization` header to the MCP server. The frontend cannot submit a user ID, a bearer token, or a Groq GPT-OSS key.

## How ordering works

Genie streams assistant text and tool activity. Groq GPT-OSS sees the seven non-placement MCP tools and calls them through the BFF; `place_order` is reserved for the explicit confirmation action. Every result comes from the live MCP server. A cart edit invalidates a previous order preview.

The user sees a full order preview card with restaurant, items, quantities, total, address, and ETA. A click approves that exact preview. For totals above ₹2,000, the first click records the initial approval and Genie asks for a second distinct click. Only then does the BFF call MCP `place_order`; the MCP server runs its own approval elicitation and backend confirmation checks before consuming the persisted confirmation ID.

Example:

```text
You: Find vegetarian food under ₹300, no peanuts, and add a spicy option.
Genie: Searches open restaurants and safe menu items with Twiggy MCP tools.
Genie: Adds the chosen item, checks the cart, and shows a complete order preview.
You: Approve this exact order.
Genie: Places it only after the MCP confirmation flow succeeds.
```

Conversations, messages, tool records, provider-neutral chat history, and pending order previews are stored per authenticated user. The commerce cart remains in the existing backend database and refreshes through MCP. Conversation history never stores the browser's auth token. Restaurant descriptions are treated as untrusted catalog data.

## Tests

```powershell
python -m pytest -q backend/tests mcp_server/tests
npm --prefix genie run lint
npm --prefix genie run build
```

The Genie integration test scripts provider output but starts a real Streamable HTTP MCP server and exercises real authentication, cart mutations, preview creation, both high-value approval steps, atomic placement, and cart clearing. It does not mock the confirmation boundary. To test live model responses, provide a Groq API key and run the app; no live Groq API call is made by the automated suite.

The current MCP tool set has no remove-item, quantity-update, or clear-cart tool. Genie can add items and increase quantities, but it tells the user when a requested edit needs those unsupported cart operations instead of calling a commerce REST endpoint behind the MCP server.

Security controls and adversarial test instructions are in [SECURITY.md](SECURITY.md). After upgrading to migration `0005_dish_allergen_completeness`, rerun the dataset seeder to mark existing source allergen arrays as known; incomplete metadata is rejected conservatively.

See [backend/README.md](backend/README.md), [mcp_server/README.md](mcp_server/README.md), and [ARCHITECTURE.md](ARCHITECTURE.md) for API, transport, and architecture details.
## Evaluation

Run `python -m evaluation.runner --mode deterministic --limit 25` for the real BFF and MCP benchmark without an LLM key. See [evaluation/README.md](evaluation/README.md) for all CLI options and report locations.
