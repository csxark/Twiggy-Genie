from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.models import Dish, Order, User
from app.services.confirmation import ConfirmationError, place_confirmed_order
from mcp_server.app.server import create_app, create_server
from mcp_server.tests.conftest import mcp_client


@pytest.mark.anyio
@pytest.mark.parametrize("amount,additional", [("1999.00", False), ("2000.00", False), ("2001.00", True), ("2500.00", True)])
async def test_actual_preview_threshold_boundaries(commerce_db, tokens, amount, additional):
    with commerce_db.begin() as db:
        db.get(Dish, "D0001").price = Decimal(amount)
    app = create_app(create_server())
    async with app.router.lifespan_context(app):
        async with mcp_client(app, tokens["bob"]) as client:
            added = await client.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D0001", "quantity": 1}]})
            assert added.structured_content["ok"] is True
            preview = await client.call_tool("preview_order", {"delivery_address": "12 Boundary Lane"})
            assert preview.structured_content["ok"] is True
            assert preview.structured_content["requires_additional_approval"] is additional


@pytest.mark.anyio
async def test_price_change_after_preview_and_missing_second_approval_reject(commerce_db, tokens):
    app = create_app(create_server())
    async with app.router.lifespan_context(app):
        async with mcp_client(app, tokens["bob"]) as client:
            await client.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D0002", "quantity": 1}]})
            preview = await client.call_tool("preview_order", {"delivery_address": "12 Boundary Lane"})
            assert preview.structured_content["requires_additional_approval"] is True
            with commerce_db.begin() as db:
                with pytest.raises(ConfirmationError) as missing_second:
                    place_confirmed_order(db, db.get(User, 2), preview.structured_content["confirmation_id"], explicit_user_approval=True, additional_high_value_approval=False)
                assert missing_second.value.code == "ADDITIONAL_APPROVAL_REQUIRED"
            with commerce_db.begin() as db:
                db.get(Dish, "D0002").price = Decimal("2502.00")
            changed_price = await client.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
            assert changed_price.structured_content["error"]["code"] == "CONFIRMATION_CART_CHANGED"
    with commerce_db() as db:
        assert db.scalar(select(func.count()).select_from(Order).where(Order.user_id == 2)) == 0
