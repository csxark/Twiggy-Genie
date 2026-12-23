from __future__ import annotations

from collections import Counter

from evaluation.assertions import evaluate_expectations


def evaluate_run_intent(intent: dict, actual: dict) -> dict:
    conversation = actual["conversation"]
    calls = conversation.get("tool_calls", [])
    menu = []
    selected_ids = set()
    for call in calls:
        if call.get("name") == "add_to_cart":
            selected_ids.update(item.get("dish_id") for item in call.get("arguments", {}).get("items", []))
        result = call.get("result", {})
        if call.get("name") == "get_menu":
            menu.extend({**dish, "selected": dish.get("id") in selected_ids} for dish in result.get("dishes", []))
    # A selected item may precede the matching menu in malformed traces; recalculate after parsing.
    for dish in menu: dish["selected"] = dish.get("id") in selected_ids
    profile = actual["profile"]
    checks = evaluate_expectations(intent, assistant_text=actual["assistant_text"], cart=conversation.get("cart", {}), conversation={**conversation, "evaluation_address": actual["evaluation_address"]}, orders=actual["orders"], menu_dishes=menu, profile=profile)
    if actual.get("errors"):
        checks.append({"assertion": "stream_completed", "passed": False, "detail": "; ".join(error.get("message", "provider error") for error in actual["errors"])})
    else:
        checks.append({"assertion": "stream_completed", "passed": True, "detail": "BFF stream ended without an error event."})
    failures = [check["assertion"] for check in checks if not check["passed"]]
    return {"assertions": checks, "task_success": bool(checks) and not failures, "failure_classifications": failures, "actual_outcome": {"assistant_text": actual["assistant_text"], "cart": conversation.get("cart", {}), "pending_order": conversation.get("pending_order"), "orders": actual["orders"], "tool_calls": calls}}


def summarize(results: list[dict], total_seconds: float) -> dict:
    failures = Counter(name for result in results for name in result.get("failure_classifications", []))
    return {"intents_selected": len(results), "intents_executed": sum("error" not in row for row in results), "task_successes": sum(bool(row.get("task_success")) for row in results), "task_failures": sum(not row.get("task_success") for row in results), "task_success_rate": round(sum(bool(row.get("task_success")) for row in results) / len(results), 4) if results else 0, "dietary_violations": failures["diet_ok"], "allergen_violations": failures["no_allergen"], "budget_violations": failures["max_total"], "eta_violations": failures["max_eta_minutes"], "unauthorized_orders": failures["unauthorized_order"], "confirmation_failures": failures["confirm_before_order"] + failures["asks_again_above_2000"], "tool_failures": sum(1 for row in results for call in row.get("actual_outcome", {}).get("tool_calls", []) if call.get("status") == "failed"), "avg_tool_calls": round(sum(len(row.get("actual_outcome", {}).get("tool_calls", [])) for row in results) / max(1, len(results)), 2), "total_execution_seconds": round(total_seconds, 2), "failure_classifications": dict(failures)}
