from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


def write_report(report: dict, directory: Path) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    historical = directory / "runs" / report["run_id"]
    historical.mkdir(parents=True, exist_ok=False)
    json_path = historical / "latest.json"
    md_path = historical / "latest.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    summary = report["summary"]
    lines = [f"# Twiggy Genie evaluation — {report['run_id']}", "", f"- Mode: {report['mode']}", f"- Selected / executed: {summary.get('intents_selected', 0)} / {summary.get('intents_executed', 0)}", f"- Passed / failed: {summary.get('task_successes', 0)} / {summary.get('task_failures', 0)}", f"- Success rate: {summary.get('task_success_rate', 0):.1%}", f"- Model cost: {summary.get('llm_cost', 'unknown')}", "", "## Intent results", "", "| ID | Status | Duration (ms) | Assertions | MCP tools |", "|---:|:---|---:|---:|---:|"]
    for row in report["results"]:
        lines.append(f"| {row['intent_id']} | {'PASS' if row.get('task_success') else 'FAIL'} | {row.get('duration_ms', 0):.1f} | {sum(a['passed'] for a in row.get('assertions', []))}/{len(row.get('assertions', []))} | {len(row.get('actual_outcome', {}).get('tool_calls', []))} |")
    lines += ["", "## Constraint violations", "", "```json", json.dumps({key: report["summary"].get(key, 0) for key in ("dietary_violations", "allergen_violations", "budget_violations", "eta_violations", "unauthorized_orders", "confirmation_failures", "tool_failures")}, indent=2), "```", "", "## Per-intent details", ""]
    for row in report["results"]:
        lines += [f"### Intent {row['intent_id']}", "", f"- Expected: `{json.dumps(row.get('expected_outcome', {}), ensure_ascii=False)}`", f"- Actual: `{json.dumps(row.get('actual_outcome', {}), ensure_ascii=False, default=str)[:2500]}`", f"- Failure classes: `{', '.join(row.get('failure_classifications', [])) or 'none'}`", ""]
    lines += ["Deterministic mode reports model cost as N/A. Live cost requires provider-reported usage and the versioned price book.", ""]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    shutil.copy2(json_path, directory / "latest.json")
    shutil.copy2(md_path, directory / "latest.md")
    return json_path, md_path
