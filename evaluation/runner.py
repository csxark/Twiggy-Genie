from __future__ import annotations

import argparse
import asyncio
import gc
import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import dotenv_values

from evaluation.agent_client import GenieClient
from evaluation.config import PRICING_PATH, REPORT_DIR, ROOT
from evaluation.cost_calculator import calculate_cost
from evaluation.evaluator import evaluate_run_intent, summarize
from evaluation.intent_loader import INTENTS_PATH, load_intents
from evaluation.metrics import latency_summary
from evaluation.reporting import write_report


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


async def run(*, ids: set[int] | None = None, limit: int | None = None, mode: str = "deterministic", report_dir: Path = REPORT_DIR, allow_small: bool = False) -> dict:
    intents = load_intents(ids=ids)
    if limit is not None: intents = intents[:limit]
    if len(intents) < 25 and not allow_small:
        raise ValueError(f"Selected {len(intents)} intents; at least 25 are required unless --allow-small is set")
    if mode not in {"live", "deterministic"}: raise ValueError("Mode must be deterministic or live")
    env_file_key = dotenv_values(ROOT / ".env").get("GROQ_API_KEY")
    if mode == "live" and not (os.environ.get("GROQ_API_KEY") or env_file_key):
        raise RuntimeError("Live mode requires GROQ_API_KEY; no services or evaluation users were started")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(3)
    total_started = time.perf_counter()
    rows: list[dict] = []
    backend_port, mcp_port = _free_port(), _free_port()
    with tempfile.TemporaryDirectory(prefix="twiggy-eval-", ignore_cleanup_errors=True) as scratch:
        db_file = Path(scratch, "evaluation.sqlite")
        os.environ.update({"DATABASE_URL": f"sqlite:///{db_file.as_posix()}", "JWT_SECRET": secrets.token_urlsafe(48), "APP_ENV": "development", "MCP_PUBLIC_URL": f"http://127.0.0.1:{mcp_port}/mcp", "TWIGGY_EVAL_DETERMINISTIC": "1" if mode == "deterministic" else "0"})
        try:
            subprocess.run([sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"], cwd=ROOT / "backend", check=True, capture_output=True, text=True)
        except FileNotFoundError as exc:
            raise RuntimeError("Alembic is missing; install backend/requirements.txt") from exc
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"Database migration failed: {exc.stderr[-1500:]}") from exc
        from backend.scripts.seed_data import seed
        seed(ROOT / "twiggy_genie_v1")
        try:
            import uvicorn
        except ImportError as exc:
            raise RuntimeError("Uvicorn is missing; install backend/requirements.txt") from exc
        from backend.app.main import app as backend_app
        from mcp_server.app.server import app as mcp_app
        servers = [uvicorn.Server(uvicorn.Config(mcp_app, host="127.0.0.1", port=mcp_port, log_level="error")), uvicorn.Server(uvicorn.Config(backend_app, host="127.0.0.1", port=backend_port, log_level="error"))]
        jobs = [asyncio.create_task(server.serve()) for server in servers]
        base_url = f"http://127.0.0.1:{backend_port}"
        try:
            ready = False
            async with httpx.AsyncClient(timeout=2) as health:
                for _ in range(300):
                    try:
                        api_ok = (await health.get(f"{base_url}/health")).status_code == 200
                        mcp_ok = (await health.get(f"http://127.0.0.1:{mcp_port}/health")).status_code == 200
                        if api_ok and mcp_ok: ready = True; break
                    except httpx.HTTPError: pass
                    await asyncio.sleep(.05)
            if not ready: raise RuntimeError("Backend and Streamable HTTP MCP services did not become healthy")
            client = GenieClient(base_url)
            try:
                for intent in intents:
                    started = time.perf_counter()
                    try:
                        actual = await client.run(intent, run_id)
                        evaluated = evaluate_run_intent(intent, actual)
                        pricebook = json.loads(PRICING_PATH.read_text(encoding="utf-8"))
                        cost = calculate_cost(actual["usage"], pricebook) if mode == "live" else None
                        rows.append({"intent_id": intent["id"], "expected_outcome": intent["expect"], "duration_ms": actual["duration_ms"], "first_event_ms": actual["first_event_ms"], "tool_events": actual["tool_events"], "usage": actual["usage"], "estimated_cost_usd": str(cost) if cost is not None else ("N/A" if mode == "deterministic" else None), "conversation_id": actual["conversation"]["id"], **evaluated})
                    except Exception as exc:
                        rows.append({"intent_id": intent["id"], "expected_outcome": intent["expect"], "duration_ms": (time.perf_counter() - started) * 1000, "task_success": False, "failure_classifications": ["execution_error"], "error": f"{type(exc).__name__}: {exc}", "assertions": [], "tool_events": [], "actual_outcome": {}})
            finally:
                await client.close()
        finally:
            for server in servers: server.should_exit = True
            await asyncio.gather(*jobs, return_exceptions=True)
            from backend.app.db.session import engine
            engine.dispose(close=True)
            gc.collect()
            await asyncio.sleep(.25)
    elapsed = time.perf_counter() - total_started
    summary = summarize(rows, elapsed)
    summary["latency_ms"] = latency_summary([row["duration_ms"] for row in rows])
    summary["first_event_latency_ms"] = latency_summary([row["first_event_ms"] for row in rows if row.get("first_event_ms") is not None])
    summary["llm_cost"] = "N/A (deterministic provider)" if mode == "deterministic" else "unknown unless provider usage is reported"
    if mode == "live":
        reported_costs = [float(row["estimated_cost_usd"]) for row in rows if row.get("estimated_cost_usd") not in (None, "N/A")]
        summary["llm_cost"] = round(sum(reported_costs), 8) if reported_costs else "unknown (provider did not report usable token usage)"
    summary["reported_token_usage"] = None if mode == "deterministic" else {"input": sum((row.get("usage") or {}).get("input_tokens", 0) for row in rows), "cached_input": sum((row.get("usage") or {}).get("cached_tokens", 0) for row in rows), "output": sum((row.get("usage") or {}).get("output_tokens", 0) for row in rows)}
    report = {"run_id": run_id, "created_at": datetime.now(timezone.utc).isoformat(), "mode": mode, "provider": "scripted deterministic planner" if mode == "deterministic" else "GroqCloud OpenAI-compatible Chat Completions", "model": "deterministic" if mode == "deterministic" else os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b"), "dataset": str(INTENTS_PATH.relative_to(ROOT)), "dataset_sha256": hashlib.sha256(INTENTS_PATH.read_bytes()).hexdigest(), "git_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip() or None, "pricing": json.loads(PRICING_PATH.read_text(encoding="utf-8")) if mode == "live" else None, "summary": summary, "results": rows}
    write_report(report, report_dir)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Twiggy Genie evaluation through its BFF and MCP server")
    parser.add_argument("--mode", choices=["live", "deterministic"], default="deterministic")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--all", action="store_true", help="Run all official intents")
    parser.add_argument("--intent-id", type=int)
    parser.add_argument("--intent-ids", help="Comma-separated official intent IDs")
    parser.add_argument("--report-dir", type=Path, default=REPORT_DIR)
    parser.add_argument("--allow-small", action="store_true")
    args = parser.parse_args()
    selectors = sum(bool(value) for value in (args.all, args.intent_id is not None, args.intent_ids))
    if selectors > 1: parser.error("Use only one of --all, --intent-id, or --intent-ids")
    ids = {args.intent_id} if args.intent_id is not None else ({int(value) for value in args.intent_ids.split(",")} if args.intent_ids else None)
    limit = None if args.all else args.limit
    if args.intent_id is not None: args.allow_small = True
    if args.intent_ids: args.allow_small = True
    try:
        report = asyncio.run(run(ids=ids, limit=limit, mode=args.mode, report_dir=args.report_dir, allow_small=args.allow_small))
    except (RuntimeError, ValueError) as exc:
        parser.exit(2, f"evaluation error: {exc}\n")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__": main()
