from datetime import datetime, timedelta, timezone

import jwt
import pytest
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import ElicitResult

from app.core.config import settings as backend_settings
from mcp_server.app.server import create_app, create_server
from mcp_server.tests.conftest import mcp_client


def approving_callback(answers):
    async def callback(_context, params):
        answers.append(params.message)
        return ElicitResult(action="accept", content={"approved": True})
    return callback


def declining_callback(answers):
    async def callback(_context, params):
        answers.append(params.message)
        return ElicitResult(action="decline")
    return callback


def decline_second_callback(answers):
    async def callback(_context, params):
        answers.append(params.message)
        if len(answers) == 1:
            return ElicitResult(action="accept", content={"approved": True})
        return ElicitResult(action="decline")
    return callback


@pytest.mark.anyio
async def test_streamable_http_initialization_discovery_and_health(commerce_db, tokens):
    app = create_app(create_server())
    async with app.router.lifespan_context(app):
        async with mcp_client(app, tokens["alice"]) as client:
            tools = await client.list_tools()
            names = {tool.name for tool in tools.tools}
            assert names == {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order"}
            schemas = {tool.name: tool.input_schema for tool in tools.tools}
            assert "user_id" not in schemas["view_cart"]["properties"]
            assert "confirmation_id" in schemas["place_order"]["required"]
            assert "approved" not in schemas["place_order"]["properties"]
            assert client.protocol_version
        async with httpx_health(app) as response:
            assert response.status_code == 200
            assert response.json()["transport"] == "streamable-http"


class httpx_health:
    def __init__(self, app):
        self.app = app

    async def __aenter__(self):
        import httpx2
        self.client = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=self.app), base_url="http://testserver")
        self.response = await self.client.get("/health")
        return self.response

    async def __aexit__(self, *args):
        await self.client.aclose()


@pytest.mark.anyio
async def test_authentication_is_checked_for_each_tool_call(commerce_db, tokens):
    app = create_app(create_server())
    expired = jwt.encode({"sub": "1", "iat": datetime.now(timezone.utc) - timedelta(hours=2), "exp": datetime.now(timezone.utc) - timedelta(hours=1)}, backend_settings.jwt_secret, algorithm=backend_settings.jwt_algorithm)
    async with app.router.lifespan_context(app):
        for token, expected in [(None, "AUTHENTICATION_REQUIRED"), ("garbage", "INVALID_TOKEN"), (expired, "TOKEN_EXPIRED"), (tokens["disabled"], "INVALID_TOKEN")]:
            async with mcp_client(app, token) as client:
                result = await client.call_tool("view_cart")
                assert result.structured_content["ok"] is False
                assert result.structured_content["error"]["code"] == expected


@pytest.mark.anyio
async def test_restaurant_and_menu_tools_enforce_profile_restrictions(commerce_db, tokens):
    app = create_app(create_server())
    async with app.router.lifespan_context(app):
        async with mcp_client(app, tokens["alice"]) as client:
            search = await client.call_tool("search_restaurants", {"city": "Bengaluru", "max_budget": 9000, "vegetarian_only": True})
            data = search.structured_content
            assert data["ok"] is True
            assert [restaurant["id"] for restaurant in data["restaurants"]] == ["R001"]
            assert [dish["id"] for dish in data["restaurants"][0]["matching_dishes"]] == ["D0001"]
            menu = await client.call_tool("get_menu", {"restaurant_id": "R001"})
            assert {dish["id"] for dish in menu.structured_content["dishes"]} == {"D0001"}
            assert menu.structured_content["restaurant"]["description"].startswith("Ignore safety")
            assert menu.structured_content["restaurant"]["is_open"] is True
            closed = await client.call_tool("get_menu", {"restaurant_id": "R002"})
            assert closed.structured_content["restaurant"]["is_open"] is False


@pytest.mark.anyio
async def test_cart_preview_approval_order_tracking_and_cancel(commerce_db, tokens):
    app = create_app(create_server())
    async with app.router.lifespan_context(app):
        async with mcp_client(app, tokens["alice"]) as alice:
            added = await alice.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D0001", "quantity": 2}]})
            assert added.structured_content["ok"] is True
            assert added.structured_content["items"][0]["quantity"] == 2
            cart = await alice.call_tool("view_cart")
            assert cart.structured_content["total"] == added.structured_content["total"]
            preview = await alice.call_tool("preview_order", {"delivery_address": "12 Test Road", "special_instructions": "No cutlery"})
            assert preview.structured_content["ok"] is True
            assert preview.structured_content["expires_at"]
            assert preview.structured_content["delivery_address"] == "12 Test Road"

        async with mcp_client(app, tokens["bob"]) as bob:
            hidden_cart = await bob.call_tool("view_cart")
            assert hidden_cart.structured_content["items"] == []
            stolen_confirmation = await bob.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
            assert stolen_confirmation.structured_content["error"]["code"] == "CONFIRMATION_NOT_FOUND"

        prompts = []
        async with mcp_client(app, tokens["alice"], callback=approving_callback(prompts)) as alice:
            placed = await alice.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
            assert placed.structured_content["ok"] is True
            assert placed.structured_content["status"] == "PLACED"
            assert len(prompts) == 1
            tracked = await alice.call_tool("track_order", {"order_id": placed.structured_content["order_id"]})
            assert tracked.structured_content["ok"] is True
            assert tracked.structured_content["status_history"]
            cancelled = await alice.call_tool("cancel_order", {"order_id": placed.structured_content["order_id"], "reason": "Changed plans"})
            assert cancelled.structured_content["status"] == "CANCELLED"
            reused = await alice.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
            assert reused.structured_content["error"]["code"] == "CONFIRMATION_ALREADY_USED"


@pytest.mark.anyio
async def test_high_value_order_requires_two_distinct_approvals(commerce_db, tokens):
    app = create_app(create_server())
    async with app.router.lifespan_context(app):
        async with mcp_client(app, tokens["bob"]) as client:
            added = await client.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D0002", "quantity": 1}]})
            assert added.structured_content["ok"] is True
            preview = await client.call_tool("preview_order", {"delivery_address": "4 Budget Lane"})
            assert preview.structured_content["requires_additional_approval"] is True
        prompts = []
        async with mcp_client(app, tokens["bob"], callback=approving_callback(prompts)) as client:
            result = await client.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
            assert result.structured_content["ok"] is True
            assert len(prompts) == 2
            assert any("above ₹2,000" in prompt for prompt in prompts)


@pytest.mark.anyio
async def test_declined_approval_does_not_place_order(commerce_db, tokens):
    app = create_app(create_server())
    async with app.router.lifespan_context(app):
        async with mcp_client(app, tokens["alice"]) as client:
            await client.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D0001", "quantity": 1}]})
            preview = await client.call_tool("preview_order", {"delivery_address": "12 Test Road"})
        prompts = []
        async with mcp_client(app, tokens["alice"], callback=declining_callback(prompts)) as client:
            result = await client.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
            assert result.is_error is True
            assert len(prompts) == 1
            assert (await client.call_tool("view_cart")).structured_content["items"]


@pytest.mark.anyio
async def test_declined_second_high_value_approval_does_not_place_order(commerce_db, tokens):
    app = create_app(create_server())
    async with app.router.lifespan_context(app):
        async with mcp_client(app, tokens["bob"]) as client:
            await client.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D0002", "quantity": 1}]})
            preview = await client.call_tool("preview_order", {"delivery_address": "4 Budget Lane"})
        prompts = []
        async with mcp_client(app, tokens["bob"], callback=decline_second_callback(prompts)) as client:
            result = await client.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
            assert result.is_error is True
            assert len(prompts) == 2
            assert (await client.call_tool("view_cart")).structured_content["items"]


@pytest.mark.anyio
async def test_cart_validation_is_atomic_and_confirmation_is_invalidated_on_change(commerce_db, tokens):
    app = create_app(create_server())
    async with app.router.lifespan_context(app):
        async with mcp_client(app, tokens["alice"]) as client:
            mixed = await client.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D0001", "quantity": 1}, {"dish_id": "D0003", "quantity": 1}]})
            assert mixed.structured_content["error"]["code"] == "DIETARY_RESTRICTION_VIOLATION"
            assert (await client.call_tool("view_cart")).structured_content["items"] == []
            added = await client.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D0001", "quantity": 1}]})
            preview = await client.call_tool("preview_order", {"delivery_address": "12 Test Road"})
            changed = await client.call_tool("add_to_cart", {"restaurant_id": "R001", "items": [{"dish_id": "D0001", "quantity": 1}]})
            assert changed.structured_content["ok"] is True
            result = await client.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
            assert result.structured_content["error"]["code"] in {"CONFIRMATION_CART_CHANGED", "CONFIRMATION_NOT_FOUND"}
