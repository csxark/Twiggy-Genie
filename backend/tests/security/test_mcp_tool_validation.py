import pytest
from pydantic import ValidationError

from mcp_server.app.schemas.cart import CartItemInput
from mcp_server.app.server import create_server


@pytest.mark.parametrize("value", [0, -1, 100, "one"])
def test_cart_tool_quantity_schema_rejects_invalid_values(value):
    with pytest.raises(ValidationError):
        CartItemInput(dish_id="D0001", quantity=value)


@pytest.mark.anyio
async def test_all_eight_tool_contract_names_remain_unchanged():
    names = {tool.name for tool in await create_server().list_tools()}
    assert names == {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order"}
