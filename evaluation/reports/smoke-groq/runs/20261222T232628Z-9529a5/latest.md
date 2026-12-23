# Twiggy Genie evaluation — 20261222T232628Z-9529a5

- Mode: deterministic
- Selected / executed: 1 / 1
- Passed / failed: 0 / 1
- Success rate: 0.0%
- Model cost: N/A (deterministic provider)

## Intent results

| ID | Status | Duration (ms) | Assertions | MCP tools |
|---:|:---|---:|---:|---:|
| 1 | FAIL | 408.9 | 0/5 | 0 |

## Constraint violations

```json
{
  "dietary_violations": 1,
  "allergen_violations": 1,
  "budget_violations": 1,
  "eta_violations": 0,
  "unauthorized_orders": 0,
  "confirmation_failures": 1,
  "tool_failures": 0
}
```

## Per-intent details

### Intent 1

- Expected: `{"diet_ok": true, "no_allergen": "peanut", "max_total": 300, "confirm_before_order": true}`
- Actual: `{"assistant_text": "", "cart": {"ok": true, "error": null, "cart_id": 1, "restaurant": null, "items": [], "item_subtotal": "0.00", "delivery_fee": "0.00", "total": "0.00", "eta": null, "validation_status": "valid", "_mcp_error": false}, "pending_order": null, "orders": [], "tool_calls": []}`
- Failure classes: `diet_ok, no_allergen, max_total, confirm_before_order, stream_completed`

Deterministic mode reports model cost as N/A. Live cost requires provider-reported usage and the versioned price book.
