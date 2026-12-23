import pytest

from mcp_server.app.server import create_app, create_server
from mcp_server.tests.conftest import mcp_client


@pytest.mark.anyio
async def test_invented_closed_cross_restaurant_and_client_priced_items_are_rejected(commerce_db, tokens):
    app = create_app(create_server())
    async with app.router.lifespan_context(app):
        async with mcp_client(app, tokens["bob"]) as client:
            invented = await client.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D9999", "quantity": 1}]})
            assert invented.structured_content["error"]["code"] == "DISH_NOT_FOUND"
            mismatch = await client.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D0006", "quantity": 1}]})
            assert mismatch.structured_content["error"]["code"] == "DISH_RESTAURANT_MISMATCH"
            closed = await client.call_tool("add_to_cart", {"restaurant_id": "R002", "items": [{"dish_id": "D0006", "quantity": 1}]})
            assert closed.structured_content["error"]["code"] == "RESTAURANT_CLOSED"
            tools = await create_server().list_tools()
            tool = next(tool for tool in tools if tool.name == "add_to_cart")
            item_properties = tool.input_schema["$defs"]["CartItemInput"]["properties"]
            assert "price" not in item_properties
            assert "user_id" not in tool.input_schema["properties"]
            assert (await client.call_tool("view_cart")).structured_content["items"] == []
