# Twiggy Genie frontend

React, TypeScript and Vite client for the Twiggy Genie landing page and authenticated ordering experience.

## Local development

From the repository root, start FastAPI on port 8000, then run:

```powershell
npm --prefix genie install
npm --prefix genie run dev
```

Vite proxies `/api` to `http://127.0.0.1:8000`. Copy `genie/.env.example` to `genie/.env` only when you need to override the proxy target or use a separately hosted API. `VITE_API_BASE_URL` is a public API origin only; never place database, JWT or Groq secrets in frontend variables.

The landing page previews the seeded menu; sign in to use the personalized API-backed chat. The BFF owns authentication, persisted conversations, MCP calls, cart state and explicit order confirmation. Food preferences are editable from the signed-in profile controls.

```powershell
npm --prefix genie run lint
npm --prefix genie run build
```
