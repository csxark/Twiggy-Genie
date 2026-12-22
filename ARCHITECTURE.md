# Twiggy Genie architecture

```mermaid
flowchart LR
  Browser[React and Vite] -->|same-origin cookie| BFF[FastAPI Genie BFF]
  BFF -->|Gemini Interactions API| Gemini[Gemini model]
  BFF -->|Streamable HTTP and Twiggy JWT| MCP[Existing MCP server]
  MCP --> Services[Shared commerce services]
  Services --> DB[(Commerce and conversation database)]
  BFF -->|conversation state| DB
```

## Request and trust boundaries

The browser receives only a Twiggy profile, conversation data, tool activity, cart data, and order preview. Signup/login put the existing Twiggy JWT in an HTTP-only same-site cookie scoped to `/api/genie`. The FastAPI BFF validates that cookie, derives the user from the signed JWT, and forwards the JWT only as the MCP `Authorization: Bearer` header. Browser writes also check their `Origin` against `GENIE_ALLOWED_ORIGINS`.

Gemini and the MCP client run in the backend. Gemini's function declarations come from live MCP discovery, with `place_order` withheld from the model. The BFF executes discovered tools using a remote Streamable HTTP MCP client. Tool results are authoritative; catalog descriptions are untrusted data.

## Chat and tool sequence

```mermaid
sequenceDiagram
  actor User
  participant UI as React UI
  participant BFF as FastAPI BFF
  participant Gemini as Gemini Interactions
  participant MCP as Twiggy MCP server
  participant DB as Shared database
  User->>UI: Send food request
  UI->>BFF: POST chat with HTTP-only session cookie
  BFF->>DB: Resolve current user and conversation
  BFF->>MCP: Discover tools using user's Twiggy JWT
  MCP-->>BFF: Tool schemas
  BFF->>Gemini: Stream prompt and MCP-derived function schemas
  Gemini-->>BFF: Text deltas or a function call
  BFF-->>UI: SSE tokens and readable tool status
  BFF->>MCP: Call selected tool with user's Twiggy JWT
  MCP->>DB: Validate and execute commerce operation
  DB-->>MCP: Persisted result
  MCP-->>BFF: Structured tool result
  BFF->>Gemini: Function result, then stream final text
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

`GenieConversation` rows are owned by a Twiggy user and persist message history, tool records/results, ordering context, pending confirmation, and Gemini's interaction ID. Confirmation IDs are returned to neither the browser nor conversation messages; they remain server-side until the MCP placement call. The real shopping cart remains in the existing cart tables and is reloaded through `view_cart`.

The current MCP interface has no remove-item, quantity-update, or clear-cart tool. Genie avoids bypassing that boundary with REST calls and reports those edit limitations to the user.

## Run structure

- `genie/`: React, TypeScript, Vite, and Tailwind responsive UI.
- `backend/app/api/routes/genie.py`: session auth, conversation endpoints, Gemini streaming loop, MCP client, and explicit order confirmation.
- `backend/app/models.py` and migration `0004_genie_conversations`: durable per-user conversation state.
- `mcp_server/`: unchanged commerce tool service, reused through Streamable HTTP.

The automated ordering integration uses a scripted Gemini response with the real HTTP MCP server and real confirmation flow. Live provider traffic requires `GEMINI_API_KEY`.
