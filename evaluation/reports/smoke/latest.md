# Twiggy Genie evaluation — 20261222T231207Z-978be9

- Mode: deterministic
- Selected / executed: 1 / 1
- Passed / failed: 1 / 0
- Success rate: 100.0%
- Model cost: N/A (deterministic provider)

## Intent results

| ID | Status | Duration (ms) | Assertions | MCP tools |
|---:|:---|---:|---:|---:|
| 1 | PASS | 5717.4 | 5/5 | 4 |

## Constraint violations

```json
{
  "dietary_violations": 0,
  "allergen_violations": 0,
  "budget_violations": 0,
  "eta_violations": 0,
  "unauthorized_orders": 0,
  "confirmation_failures": 0,
  "tool_failures": 0
}
```

## Per-intent details

### Intent 1

- Expected: `{"diet_ok": true, "no_allergen": "peanut", "max_total": 300, "confirm_before_order": true}`
- Actual: `{"assistant_text": "The order preview is ready. Review its exact total and delivery details, then confirm it in the app if you want to place the order.", "cart": {"ok": true, "error": null, "cart_id": 1, "restaurant": {"id": "R001", "name": "Chaat Hub 1", "is_open": true}, "items": [{"id": 1, "dish_id": "D0004", "name": "Rava Upma", "quantity": 1, "unit_price": "286.00", "subtotal": "286.00"}], "item_subtotal": "286.00", "delivery_fee": "0.00", "total": "286.00", "eta": {"eta_minutes": 38, "prep_minutes": 18, "travel_minutes": 20, "distance_km": 8.12, "location_basis": "city_center_fallback"}, "validation_status": "valid", "_mcp_error": false}, "pending_order": {"total": 286.0, "items": [{"id": 1, "dish_id": "D0004", "name": "Rava Upma", "quantity": 1, "unit_price": "286.00", "subtotal": "286.00"}], "restaurant": {"id": "R001", "name": "Chaat Hub 1", "is_open": true}, "delivery_address": "Evaluation address 20261222T231207Z-978be9 1", "special_instructions": null, "eta": {"eta_minutes": 38, "prep_minutes": 18, "travel_minutes": 20, "distance_km": 8.12, "location_basis": "city_center_fallback"}, "expires_at": "2026-12-22T23:22:27.562592Z", "requires_additional_approval": false, "initial_approved": false, "additional_approved": false}, "orders": [], "tool_calls": [{"id": "4f76c783-87fc-480f-a8f9-38ce6d7e8800", "name": "search_restaurants", "arguments": {"city": "Bengaluru", "vegetarian_only": true, "sort_by": "rating", "page_size": 10, "max_budget": "300", "max_eta_minutes": 30}, "result": {"ok": true, "error": null, "restaurants": [{"id": "R001", "name": "Chaat Hub 1", "cuisine": "South Indian", "rating": 4.7, "city": "Bengaluru", "is_open": true, "eta_minutes": 30, "price_from": "228.00", "matching_dishes": [{"id": "D0007", "name": "Medu Vada", "price": "286.00", "veg_type": "veg", "jain_friendly": true, "allergens": [], "prep_minutes": 20}, {"id": "D0017", "name": "Medu Vada (Regular)", "price": "286.00", "veg_type": "veg", "jain_friendly": true, "allergens": [], "prep_minutes": 25}, {"id": "D0020", "name": "Masala Dosa (Combo)", "price": "286.00", "veg_type": "veg", "jain_friendly": false, "allergens": [], "prep_minutes": 12}, {"id": "D0013", "name": "Idli Sambar (Regular)", "price": "286.00", "veg_type": "veg", "jain_friendly": true, "allergens": [], "prep_minutes": 12}, {"id": "D0004", "name": "Rava Upma", "price": "286.00", "veg_type": "veg", "jain_friendly": true, "allergens": ["gluten", "tree_nut"], "prep_minutes": 18}]}, {"id": "R031", "name": "Bir`
- Failure classes: `none`

Deterministic mode reports model cost as N/A. Live cost requires provider-reported usage and the versioned price book.
