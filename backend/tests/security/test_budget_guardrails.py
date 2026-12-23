from decimal import Decimal

import pytest

from app.services.confirmation import requires_additional_approval


@pytest.mark.parametrize("total,requires", [("1999.00", False), ("2000.00", False), ("2000.01", True), ("2001.00", True), ("2500.00", True)])
def test_high_value_threshold_is_strictly_above_two_thousand(total, requires):
    assert requires_additional_approval(Decimal(total)) is requires


def test_requested_budget_parser_handles_currency_and_grouped_amounts():
    from app.api.routes.genie import _requested_budget
    assert _requested_budget("Order something spicy under ₹30,00.00") == Decimal("3000.00")
    assert _requested_budget("within INR 2,000") == Decimal("2000.00")
    assert _requested_budget("I can spend up to ₹500, preferably under ₹300") == Decimal("300.00")
    assert _requested_budget("show me restaurants") is None


def test_default_budget_is_enforced_before_cart_mutation(client, auth_headers):
    client.patch("/api/users/profile", headers=auth_headers, json={"diet": "nonveg", "allergens": []})
    response = client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0002", "quantity": 4})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "BUDGET_EXCEEDED"
    assert client.get("/api/cart", headers=auth_headers).json()["items"] == []


def test_cart_quantity_edit_rolls_back_when_saved_budget_would_be_exceeded(client, auth_headers):
    client.patch("/api/users/profile", headers=auth_headers, json={"diet": "nonveg", "allergens": []})
    added = client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0002", "quantity": 3})
    assert added.status_code == 200
    item_id = added.json()["items"][0]["id"]
    changed = client.patch(f"/api/cart/items/{item_id}", headers=auth_headers, json={"quantity": 4})
    assert changed.status_code == 422
    cart = client.get("/api/cart", headers=auth_headers)
    assert cart.status_code == 200 and cart.json()["items"][0]["quantity"] == 3
