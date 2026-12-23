# Genie evaluation

The official `twiggy_genie_v1/intents.json` is loaded read-only. By default, a run requires at least 25 records; IDs can be selected with `--intent-ids 1,2,3`. Run from the repository root:

```powershell
python -m evaluation.runner --mode deterministic --limit 25
python -m evaluation.runner --mode deterministic --all
python -m evaluation.runner --mode live --limit 25
```

Live mode requires `GROQ_API_KEY`. It creates a temporary SQLite database, migrates and seeds it with the supplied dataset, starts the actual backend and Streamable HTTP MCP server, and creates a fresh account, profile, cart, and conversation per intent. The temporary database is removed when the run ends. JSON and Markdown reports are retained under `evaluation/reports` (or `--report-dir`).

Deterministic mode is reserved for the scripted provider adapter. It must continue to traverse the actual BFF and MCP service; it is not a mocked tool benchmark and does not measure model reasoning. Token usage and cost are unknown unless the provider reports usage. Live mode uses GroqCloud `openai/gpt-oss-120b`; real token usage is captured when returned. Prices are in `pricing.json` with the official Groq model page as source. Historical runs are preserved in `reports/runs/<run_id>/`; `latest.json` and `latest.md` point to the newest run.

Unit tests:

```powershell
python -m pytest tests/evaluation
```
