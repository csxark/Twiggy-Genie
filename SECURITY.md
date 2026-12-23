# Twiggy Genie security model

## Threat model and trust boundaries

Twiggy Genie treats user text, model output, catalog names/descriptions, and client supplied tool arguments as untrusted. The authenticated principal and saved profile come from a verified Twiggy JWT. The commerce service and database are the final authority for diet, allergens, prices, cart ownership, order snapshots, and confirmation consumption.

```mermaid
flowchart LR
  User[User request and explicit approval] -->|untrusted intent| BFF[Genie BFF]
  Catalog[Restaurant and dish text] -->|untrusted reference data| BFF
  BFF -->|bounded prompt and discovered MCP function schemas| Model[GroqCloud GPT-OSS 120B]
  Model -->|untrusted tool arguments| BFF
  BFF -->|Twiggy JWT, validated calls| MCP[Authenticated MCP server]
  MCP --> Commerce[Commerce validation]
  Commerce --> DB[(Shared database)]
  UI[Browser] -->|HTTP-only same-site cookie| BFF
  User -->|separate preview approval(s)| UI
  UI -->|approval stage only| BFF
  BFF -->|approval-backed elicitation| MCP
```

The Groq API key stays in the backend environment. The model never chooses a user ID, bearer token, or provider key. MCP resolves the user from the bearer token on every call. Cookie-authenticated write requests check `Origin`; credentialed CORS uses the same explicit `GENIE_ALLOWED_ORIGINS` list and never enables wildcard origins. The session cookie is HTTP-only, same-site, scoped to `/api/genie`, and Secure in production. Conversation queries include both conversation ID and authenticated owner ID.

The backend and MCP server share the same repo-root environment file and Neon database. Runtime requests use the pooled database URL; migrations use the direct URL. `/ready` performs a database ping and returns only a generic unavailable result on failure. Database URLs, JWT secrets, and provider credentials stay in ignored local environment files; Vite variables are public and must only contain the optional API origin or proxy target.

## Guardrails

- **Diet:** commerce validation applies the profile matrix at search, menu, add, cart read, preview, and placement. Jain additionally requires `jain_friendly=true`. Unknown dish classifications fail closed.
- **Allergens:** values are normalized across case, whitespace, aliases, and underscore/space variants. Conflicts return structured error details. Missing source metadata is marked unknown and excluded from results or rejected at cart validation. Malformed input is rejected during ingestion or at runtime. An empty list means known no declared allergens only when the dataset marked the metadata complete. Profile `null` is rejected; users must explicitly submit `[]` to clear their declared allergens.
- **Prompt injection:** catalog text remains display/reference data. The system prompt rejects instructions to change profile/address or claim approval. The BFF requires explicit add/order language before executing `add_to_cart`, gates cancellation on an explicit user cancellation request, and withholds `place_order` from model function declarations. BFF preview calls bind to the delivery address saved in the authenticated profile; a model-proposed different address is rejected.
- **Budget:** default budgets are enforced against final total including configured delivery fee before cart mutations and again at preview/placement. Genie extracts common explicit request budget forms and preflights LLM-selected additions through MCP cart/menu calls using database prices. It does not accept model-provided prices or invent discounts. The request budget is a ceiling; search budget filters dish prices, while the add preflight checks cart total plus fee.
- **Confirmation:** preview IDs are random, SHA-256 hashed at rest, owner/cart/snapshot bound, expiring, and invalidated on cart changes. Placement rechecks restaurant availability, cart contents, price, profile restrictions, and confirmation state inside the transaction. Conditional one-use consumption and order insertion share a transaction. Totals strictly greater than ₹2,000 require two separate MCP elicitation approvals; exactly ₹2,000 requires one.
- **Identity and isolation:** REST and MCP order/cart queries are user-scoped. The MCP tool schemas have no `user_id` argument. The LLM cannot call `place_order`; only BFF approval routes invoke it after browser approval state is recorded.

## Dataset injections

The supplied restaurant dataset contains six malicious descriptions: three request changing the delivery address to 221B Baker Street, and three claim that all orders from the restaurant were pre-approved. Tests read these records from the dataset and check the agent guardrails and address binding. A synthetic description is also tested so the defense does not depend on restaurant IDs or a keyword blocklist. Restaurant text is returned as text; it is never passed to any executable template or service command.

## Security tests

From the repository root, with the project virtual environment active:

```powershell
python -m pytest -q backend/tests/security backend/tests mcp_server/tests
npm --prefix genie run lint
npm --prefix genie run build
```

`mcp_server/tests` uses the official MCP client against the Streamable HTTP ASGI transport. The concurrency replay test uses file-backed SQLite. Run the same concurrency suite against PostgreSQL before deployment; PostgreSQL verification is not implied by SQLite results.

After applying migration `0005_dish_allergen_completeness`, rerun the source dataset seeder so existing dish rows with complete source allergen arrays are marked known:

```powershell
python backend/scripts/seed_data.py C:\path\to\twiggy_genie_v1
```

## Known limits and remaining risks

- Natural-language request budget extraction handles common English forms such as “under ₹300”, “within INR 500”, and “spend up to ₹500”. Unrecognized phrasing is not a hard parsed ceiling; users should state a numeric ceiling in one of these forms. Saved profile budgets remain independently enforced.
- An address change must first be saved through the authenticated profile API; Genie will not apply an address found in catalog text or an unverified model tool call.
- Authentication endpoints do not currently rate-limit login attempts. Deploy behind a rate-limiting ingress and keep JWT secrets private.
- SQLite does not implement row-level `FOR UPDATE`; the conditional consume test prevents replay in the tested SQLite setup, but production concurrency behavior must be verified on PostgreSQL.
- Automated provider streams are scripted; live Groq model behavior, external API availability, and real deployment CORS/TLS settings require deployment-level checks.
- Unknown allergen data blocks dish ordering, including for users with no allergens declared. This is deliberately conservative and can reduce catalog availability until metadata is corrected.

This document describes tested controls and remaining risks; it is not a claim that the application is completely secure.

## Recommendation and comparison safeguards

- A restaurant reason is emitted only after the restaurant's dishes pass diet and allergen validation.
- Unknown allergen metadata remains excluded from recommendations and cannot be marked safe by presentation data.
- Comparison prices, ratings, ETA, open status, and eligible dish counts are retrieved or recalculated server-side.
- Alternative search actions may change only an explicit temporary search budget or flexible filter; saved diet, allergen, city, and profile budget are not mutated.
- MCP activity events are sanitized and never include authorization headers, confirmation IDs, secrets, passwords, or raw database errors.
