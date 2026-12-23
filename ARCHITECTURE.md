# Twiggy Genie architecture

```mermaid
flowchart LR
  User[User] --> UI[Genie React Frontend]
  UI -->|same-origin HTTP-only cookie| BFF[FastAPI BFF]
  BFF -->|OpenAI-compatible Chat Completions| Groq[GroqCloud GPT-OSS 120B]
  Groq -->|function call| BFF
  BFF -->|Streamable HTTP plus Twiggy JWT| Client[MCP Client]
  Client --> MCP[Authenticated Twiggy MCP Server]
  MCP --> Commerce[Commerce Services]
  Commerce --> DB[(Neon PostgreSQL)]
  MCP -->|tool result| BFF
  BFF -->|tool result and next turn| Groq
  Groq -->|streamed user-facing response| BFF
  BFF -->|SSE text, tool activity, preview| UI
```

## Request and trust boundaries

The browser receives only a Twiggy profile, conversation data, tool activity, cart data, and order preview. Signup/login put the existing Twiggy JWT in an HTTP-only same-site cookie scoped to `/api/genie`. The FastAPI BFF validates that cookie, derives the user from the signed JWT, and forwards the JWT only as the MCP `Authorization: Bearer` header. Browser writes also check their `Origin` against `GENIE_ALLOWED_ORIGINS`; credentialed CORS uses that same explicit allowlist. The frontend never connects directly to Neon.

FastAPI and MCP use one shared SQLAlchemy configuration and the same Neon database. `DATABASE_URL` is pooled for request traffic, while Alembic uses `DATABASE_URL_UNPOOLED` for direct migration connections. `/ready` on each service performs a sanitized `SELECT 1` check; `/health` remains a process check.

The provider adapter and MCP client run in the backend. The model function declarations come from live MCP discovery, with `place_order` withheld from the model. The BFF executes discovered tools using a remote Streamable HTTP MCP client. Tool results are authoritative; catalog descriptions are untrusted data. Cart-add/cancel actions require explicit user intent. BFF request-budget preflight uses actual cart and menu prices through MCP, and preview calls are bound to the saved profile address.

## Chat and tool sequence

```mermaid
sequenceDiagram
  actor User
  participant UI as React UI
  participant BFF as FastAPI BFF
  participant Groq as GroqCloud GPT-OSS Chat Completions
  participant MCP as Twiggy MCP server
  participant DB as Shared database
  User->>UI: Send food request
  UI->>BFF: POST chat with HTTP-only session cookie
  BFF->>DB: Resolve current user and conversation
  BFF->>MCP: Discover tools using user's Twiggy JWT
  MCP-->>BFF: Tool schemas
  BFF->>Groq: Stream prompt and MCP-derived function schemas
  Groq-->>BFF: Text deltas or a function call
  BFF-->>UI: SSE tokens and readable tool status
  BFF->>MCP: Call selected tool with user's Twiggy JWT
  MCP->>DB: Validate and execute commerce operation
  DB-->>MCP: Persisted result
  MCP-->>BFF: Structured tool result
  BFF->>Groq: Function result, then stream final text
  BFF-->>UI: Assistant text, preview, cart update, completion
```

## Preview and confirmation sequence

```mermaid
sequenceDiagram
  actor User
  participant UI as React UI
  participant BFF as FastAPI BFF
  participant MCP as Twiggy MCP server
  participant DB as Shared database
  User->>UI: Ask to order
  UI->>BFF: Chat request
  BFF->>MCP: add_to_cart and preview_order
  MCP->>DB: Persist hashed, expiring confirmation bound to cart and price snapshot
  MCP-->>BFF: Preview plus confirmation ID
  BFF->>DB: Store server-only pending confirmation in owned conversation
  BFF-->>UI: Full preview without the confirmation ID
  User->>UI: Explicitly approve exact preview
  UI->>BFF: Confirm initial approval
  alt Total above ₹2,000
    BFF-->>UI: Request separate additional approval
    User->>UI: Explicit additional approval
    UI->>BFF: Confirm additional approval
  end
  BFF->>MCP: place_order with the persisted confirmation ID
  MCP-->>BFF: Elicit explicit approval request(s)
  BFF->>MCP: Respond from separately recorded UI approval(s)
  MCP->>DB: Consume confirmation and insert order atomically
  MCP-->>BFF: Order result
  BFF-->>UI: Order status and refreshed cart
```

The UI approval is recorded against the server-side conversation's pending confirmation. The BFF invokes MCP `place_order` only after the user click(s); it responds to the MCP server's elicitation requests only from those recorded approvals. The MCP server still checks owner, expiry, cart snapshot, availability, dietary rules, allergens, price, and one-use consumption.

## Persistence

`GenieConversation` rows are owned by a Twiggy user and persist message history, tool records/results, ordering context, pending confirmation, and provider-neutral Chat Completions history; legacy Gemini interaction IDs are retained only for historical compatibility and are no longer used. Confirmation IDs are returned to neither the browser nor conversation messages; they remain server-side until the MCP placement call. The real shopping cart remains in the existing cart tables and is reloaded through `view_cart`.

The current MCP interface has no remove-item, quantity-update, or clear-cart tool. Genie avoids bypassing that boundary with REST calls and reports those edit limitations to the user. Dietary and allergen rules are enforced in commerce services, including cart reads. Dish allergen completeness is tracked independently; unknown metadata fails closed.

See [SECURITY.md](SECURITY.md) for the threat model, attacker cases, confirmation lifecycle, and adversarial test instructions.

## Run structure

- `genie/`: React, TypeScript, Vite, and Tailwind responsive UI.
- `backend/app/api/routes/genie.py`: session auth, conversation endpoints, provider-neutral streamed tool loop, MCP client, and explicit order confirmation.
- `backend/app/models.py` and migrations `0004_genie_conversations` / `0006_groq_provider_history`: durable per-user conversation state.
- `mcp_server/`: unchanged commerce tool service, reused through Streamable HTTP.

The automated ordering integration uses a scripted deterministic provider response with the real HTTP MCP server and real confirmation flow. Live provider traffic uses `openai/gpt-oss-120b` and requires `GROQ_API_KEY`.

## Recommendation, comparison, alternative, and timeline data

- MCP search results include optional recommendation reasons, scores, and eligible dish counts derived only from filtered catalogue records.
- Comparison endpoints re-fetch menus and reapply profile restrictions; frontend prices and ratings are never authoritative.
- Empty-result alternatives are server-structured and identify hard versus temporary search constraints.
- Tool stream events include operation, start/completion timestamps, duration, status, and sanitized display summaries.
- Order detail and tracking responses expose persisted `OrderStatusEvent` rows; the frontend renders them in a reusable timeline component.
