# Twiggy Genie MCP server

This is a separate MCP server process over Streamable HTTP. It uses the same SQLAlchemy models, JWT configuration, and commerce services as `backend/`; it does not call the REST API over loopback. Genie's current provider is GroqCloud GPT-OSS 120B, but the MCP service is provider-independent: the BFF forwards the authenticated Twiggy JWT and discovered tool calls over Streamable HTTP. Groq credentials belong only to the backend BFF; MCP authenticates tool calls with each user's Twiggy JWT.

## Run locally

Use Python 3.12+. Start from the repository root; API and MCP load the same root `.env`, regardless of process working directory:

```powershell
py -3.12 -m venv .venv-mcp
.\.venv-mcp\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt -r mcp_server/requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set the shared `DATABASE_URL` and `JWT_SECRET` in the repo-root `.env`. The MCP server and API use the same Neon database. Apply migrations with the direct URL first:

```powershell
Push-Location backend
python -m alembic upgrade head
Pop-Location
python -m uvicorn mcp_server.app.main:app --host 127.0.0.1 --port 8001
```

The MCP endpoint is `http://127.0.0.1:8001/mcp`; `/health` checks the process and `/ready` checks database connectivity. Connect a client using the current user's Twiggy bearer token in the `Authorization: Bearer <token>` header. Configure `MCP_PUBLIC_URL` to the externally reachable `/mcp` URL. Add the deployment's exact host and port to `MCP_ALLOWED_HOSTS`; place TLS at the public ingress or reverse proxy.

`APP_ENV=production` requires a JWT secret of at least 32 characters. If `JWT_ISSUER` or `JWT_AUDIENCE` is configured, the API and MCP process must share those values and existing tokens must carry matching claims. The server validates the bearer token and active user independently on each protected tool call. MCP session IDs do not identify users.

## Tools

| Tool | Purpose |
| --- | --- |
| `search_restaurants` | Search open restaurants and safe matching dishes, bounded by profile restrictions and budget |
| `get_menu` | Read a restaurant's menu with profile diet and allergen filtering |
| `add_to_cart` | Add a batch of items atomically from one open restaurant |
| `view_cart` | Read the authenticated user's cart, prices, totals, and ETA |
| `preview_order` | Validate and persist a short-lived confirmation bound to the current cart, pricing, and delivery details |
| `place_order` | Request explicit user approval, then atomically consume the confirmation and create the order; totals above ₹2,000 require a second approval |
| `track_order` | Read the authenticated user's order and status history |
| `cancel_order` | Cancel an owned order while it remains PLACED or ACCEPTED |

All results use typed structured output with a stable `ok` flag and error object. The tool schemas accept no `user_id`; the user always comes from the verified bearer token. Catalog descriptions are untrusted data and are returned as text without being executed as instructions.

Commerce services independently enforce the profile diet and normalized allergen restrictions for search, menus, cart reads, cart writes, previews, and placement. Dish allergen metadata has a completeness flag: missing/malformed metadata cannot be treated as allergen-free. After migration `0005_dish_allergen_completeness`, rerun the dataset seeder to mark complete source arrays as known.

### Client request flow

```mermaid
sequenceDiagram
  actor User
  participant AI as AI Assistant
  participant Client as MCP Client
  participant Server as MCP Server
  participant Auth as Authentication
  participant Commerce as Commerce Service
  participant DB as Database
  User->>AI: Ask for food or order help
  AI->>Client: Request a Twiggy tool
  Client->>Server: Streamable HTTP tool call + Bearer token
  Server->>Auth: Verify JWT and active account on this call
  Auth->>DB: Load authenticated user
  DB-->>Auth: User and profile
  Auth-->>Server: Authenticated principal
  Server->>Commerce: Validated operation for principal
  Commerce->>DB: Read or write commerce records
  DB-->>Commerce: Persisted result
  Commerce-->>Server: Typed result
  Server-->>Client: Structured MCP response
  Client-->>AI: Tool result
  AI-->>User: Explain result or next action
```

## Confirmations and order safety

`preview_order` generates a high-entropy confirmation ID and stores only its SHA-256 digest. The record is bound to the owner, cart, price and item snapshot, address, and instructions; it expires after `CONFIRMATION_TTL_MINUTES` (10 by default). A new preview or cart mutation invalidates prior pending confirmations. Placement revalidates restaurant availability, dietary and allergen constraints, budget, and the snapshot inside the transaction.

The MCP server uses the SDK's `Resolve` and `Elicit` flow to show order-specific approval in the client. Approval fields do not appear in the model-visible `place_order` input schema. A total strictly above ₹2,000 produces a second separate approval. Order insertion and conditional confirmation consumption happen in the same transaction, so a confirmation can place at most one order. The REST endpoint cannot produce the elicited approval and refuses placement.

```mermaid
sequenceDiagram
  actor User
  participant AI as AI Assistant
  participant Client as MCP Client
  participant MCP as MCP Server
  participant Service as Confirmation Service
  participant DB as Database
  AI->>Client: Call preview_order
  Client->>MCP: preview_order + Bearer token
  MCP->>Service: Validate cart, restrictions, price, address, ETA
  Service->>DB: Persist hashed one-use confirmation and snapshot
  DB-->>Service: Confirmation expiry and total
  MCP-->>Client: Preview and confirmation ID
  Client-->>AI: Return preview
  AI->>Client: Call place_order with confirmation ID
  Client->>MCP: place_order + Bearer token
  MCP->>DB: Resolve owner-bound, current confirmation
  MCP-->>Client: Elicit approval for exact total and address
  Client-->>User: Show approval request
  User-->>Client: Approve or decline
  opt Total above ₹2,000
    MCP-->>Client: Elicit separate additional approval
    Client-->>User: Show second approval request
    User-->>Client: Approve or decline
  end
  MCP->>Service: Revalidate snapshot and explicit approvals
  Service->>DB: Consume confirmation and insert order atomically
  DB-->>Service: Order ID and snapshots
  MCP-->>Client: Structured order result
```

## MCP Inspector and external clients

The MCP endpoint URL is `http://127.0.0.1:8001/mcp` in local setup. In MCP Inspector, choose **Streamable HTTP**, enter that URL, and add an `Authorization` request header with value `Bearer <token>`. The exact header name is `Authorization`. Use an evaluation token for local testing:

```powershell
$tokenResponse = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/eval/token -ContentType 'application/json' -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$token = $tokenResponse.token
```

Use the token as the Inspector header value `Bearer $token`. In clients that support per-server headers, configure the server URL as above and the same `Authorization` header. Keep the token in the client's secure secret store; do not place it in a shared configuration file. Tool discovery should show exactly the eight names in the table. The order flow requires client support for MCP elicitation so it can present explicit approval prompts.

Inspector UI execution has not been run as part of the automated suite; the protocol suite below uses the official MCP Python SDK client against the actual Streamable HTTP ASGI transport.

## Tests

```powershell
python -m pytest -q mcp_server/tests backend/tests
npm --prefix genie run lint
npm --prefix genie run build
```

Protocol tests connect the official MCP client to the ASGI Streamable HTTP endpoint and cover initialization, discovery, health, authentication on each call, profile filtering, cart transaction rollback, preview, approval, high-value approval, order tracking/cancellation, cross-user access, changed carts, and replay. Tests use isolated SQLite fixtures. Run an additional integration suite with PostgreSQL before deployment to verify locking behavior against the production database.

The backend security test suite covers all diet/classification pairs, malformed and unknown allergen metadata, dataset prompt injection, budget ceilings, and model-side approval separation. The MCP suite includes SQLite concurrent confirmation replay; PostgreSQL concurrency remains an operational verification step. See the repository [SECURITY.md](../SECURITY.md) for the threat model and test commands.

## Deployment notes

- Run migrations with the backend's Alembic configuration before starting MCP workers.
- Terminate TLS at a trusted ingress. Keep `MCP_ALLOWED_HOSTS` narrow and configure ingress host validation as well.
- Keep the shared JWT secret private. Do not log authorization headers, tokens, confirmation IDs, addresses, or elicitation responses.
- The SDK's stateful Streamable HTTP manager uses bounded session lifetime and capacity settings (`MCP_SESSION_IDLE_TIMEOUT` and `MCP_MAX_SESSIONS`). Use a sticky or single-process deployment unless the selected production session strategy is shared across workers.
- No OAuth authorization server is advertised: the service accepts existing Twiggy JWTs and verifies them directly per tool call.
