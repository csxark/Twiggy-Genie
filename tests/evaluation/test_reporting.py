import json

from evaluation.reporting import write_report


def test_report_writes_latest_and_immutable_run_copy(tmp_path):
    report = {"run_id": "run-1", "mode": "deterministic", "results": [], "summary": {"intents_selected": 0, "intents_executed": 0, "task_successes": 0, "task_failures": 0, "task_success_rate": 0, "llm_cost": "N/A"}}
    json_path, md_path = write_report(report, tmp_path)
    assert json_path == tmp_path / "runs" / "run-1" / "latest.json"
    assert md_path.exists() and (tmp_path / "latest.md").exists()
    assert json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))["run_id"] == "run-1"
