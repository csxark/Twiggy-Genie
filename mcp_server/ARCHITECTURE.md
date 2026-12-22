# MCP server architecture

```mermaid
flowchart LR
  Client[MCP client] --> HTTP[Streamable HTTP endpoint]
  HTTP --> Tools[Eight typed tools]
  Tools --> Auth[Per-call bearer JWT and active user check]
  Auth --> Adapter[Commerce adapters]
  Adapter --> Services[Shared commerce and confirmation services]
  Services --> ORM[SQLAlchemy transaction]
  ORM --> DB[(Shared PostgreSQL database)]
  Preview[Order preview] --> Confirmation[(Hashed one-use confirmation)]
  Approval[SDK Resolve and Elicit] --> Placement[Atomic confirmation consumption and order insert]
```

`mcp_server/app/server.py` configures a stateful Streamable HTTP endpoint with finite session idle time and maximum session count. SDK application lifespan owns the transport task group. Health is public; tool calls read `Context.headers`, verify a Twiggy bearer JWT, load an active user, and then open the transaction used by the operation. Every call repeats authentication; an MCP session is transport state only.

The server modules adapt validated tool inputs and outputs around `backend/app/services`. No tool accepts a client-selected user ID. `preview_order` creates a persisted order confirmation. `place_order` has only `confirmation_id` in its visible input schema; SDK `Resolve` dependencies load owner-bound confirmation details and request one or two user elicitation responses. The service rechecks the snapshot, conditionally consumes the confirmation, inserts order/item/status snapshots, and empties the cart in one transaction.

## Trust boundaries

- Authorization is supplied by the calling client. JWTs are signed by the API and validated by the MCP process with the shared secret and optional issuer/audience settings.
- Restaurant and dish text comes from the dataset and is untrusted. It is emitted as data only.
- Database constraints and conditional updates provide durable one-use semantics. A production PostgreSQL integration run is required to validate row locking and concurrent placement behavior before deployment.
- The MCP transport host allowlist limits DNS rebinding. Public deployments still need TLS and ingress-level controls.
