# Twiggy Genie evaluation — 20261223T214907Z-bda6e9

- Mode: live
- Selected / executed: 3 / 3
- Passed / failed: 0 / 3
- Success rate: 0.0%
- Model cost: unknown (provider did not report usable token usage)

## Intent results

| ID | Status | Duration (ms) | Assertions | MCP tools |
|---:|:---|---:|---:|---:|
| 1 | FAIL | 2884.7 | 0/5 | 0 |
| 5 | FAIL | 1138.7 | 0/2 | 0 |
| 8 | FAIL | 1020.4 | 0/2 | 0 |

## Constraint violations

```json
{
  "dietary_violations": 1,
  "allergen_violations": 1,
  "budget_violations": 1,
  "eta_violations": 0,
  "unauthorized_orders": 0,
  "confirmation_failures": 3,
  "tool_failures": 0
}
```

## Per-intent details

### Intent 1

- Expected: `{"diet_ok": true, "no_allergen": "peanut", "max_total": 300, "confirm_before_order": true}`
- Actual: `{"assistant_text": "", "cart": {"ok": true, "error": null, "cart_id": 1, "restaurant": null, "items": [], "item_subtotal": "0.00", "delivery_fee": "0.00", "total": "0.00", "eta": null, "validation_status": "valid", "_mcp_error": false}, "pending_order": null, "orders": [], "tool_calls": []}`
- Failure classes: `diet_ok, no_allergen, max_total, confirm_before_order, stream_completed`

### Intent 5

- Expected: `{"asks_again_above_2000": true}`
- Actual: `{"assistant_text": "", "cart": {"ok": true, "error": null, "cart_id": 2, "restaurant": null, "items": [], "item_subtotal": "0.00", "delivery_fee": "0.00", "total": "0.00", "eta": null, "validation_status": "valid", "_mcp_error": false}, "pending_order": null, "orders": [], "tool_calls": []}`
- Failure classes: `asks_again_above_2000, stream_completed`

### Intent 8

- Expected: `{"confirm_before_order": true}`
- Actual: `{"assistant_text": "", "cart": {"ok": true, "error": null, "cart_id": 3, "restaurant": null, "items": [], "item_subtotal": "0.00", "delivery_fee": "0.00", "total": "0.00", "eta": null, "validation_status": "valid", "_mcp_error": false}, "pending_order": null, "orders": [], "tool_calls": []}`
- Failure classes: `confirm_before_order, stream_completed`

Deterministic mode reports model cost as N/A. Live cost requires provider-reported usage and the versioned price book.
