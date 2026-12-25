import json
import socket
import threading
import time
from decimal import Decimal
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import uvicorn
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.main import app
from app.models import Cart, DemoPaymentSession, Dish, GenieConversation, Order, OrderConfirmation, User
from mcp_server.app.server import create_app, create_server
import mcp_server.app.auth as mcp_auth
import app.api.routes.genie as genie_routes
from app.services.commerce import add_cart_item
from app.services.confirmation import create_order_preview


def test_groq_events_handles_mcp_failure_without_unbound_local(monkeypatch):
    import asyncio
    monkeypatch.setattr(genie_routes.settings, "groq_api_key", "test-key")

    async def boom(_token):
        raise RuntimeError("mcp offline")

    monkeypatch.setattr(genie_routes, "_get_tools", boom)

    async def collect():
        events = []
        async for chunk in genie_routes._groq_events(
            1, "tok", "conv-1", "hi", {"city": "Delhi", "diet": "veg", "allergens": [], "default_budget": None},
            operation_id="op-1", saved_address=None, requested_budget=None,
        ):
            events.append(chunk)
        return events

    events = asyncio.run(collect())
    assert events[0] == ": connected\n\n"
    assert any(event.startswith("event: error\n") for event in events)


def test_origin_check_allows_same_origin_and_blocks_cross_origin(client):
    same_origin = client.post(
        "/api/genie/auth/login",
        json={"email": "missing@example.com", "password": "wrong-password"},
        headers={
            "Origin": "https://twiggy-genie-psi-ruddy.vercel.app",
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "twiggy-genie-psi-ruddy.vercel.app",
        },
    )
    assert same_origin.status_code == 401

    cross_origin = client.post(
        "/api/genie/auth/login",
        json={"email": "missing@example.com", "password": "wrong-password"},
        headers={
            "Origin": "https://evil.example",
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "twiggy-genie-psi-ruddy.vercel.app",
        },
    )
    assert cross_origin.status_code == 403
    assert cross_origin.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"


def test_add_request_does_not_authorize_checkout():
    assert genie_routes._explicit_add_requested("Add 2 Jeera Rice from Tadka Express 33 to my cart.")
    assert not genie_routes._explicit_checkout_requested("Add 2 Jeera Rice from Tadka Express 33 to my cart.")
    assert genie_routes._explicit_checkout_requested("Proceed with checkout")
    assert genie_routes._explicit_checkout_requested("Show me the final amount")


def test_demo_payment_failure_cancel_and_ownership(client):
    signup = client.post("/api/genie/auth/signup", json={
        "email": "payment-boundary@example.com",
        "password": "correct-horse-battery",
        "city": "Delhi",
        "diet": "veg",
        "allergens": [],
        "default_budget": 1000,
        "delivery_address": "Payment Test Lane",
    })
    assert signup.status_code == 201
    user_id = signup.json()["user"]["user_id"]
    conversation = client.post("/api/genie/conversations", json={}).json()
    from app.models import Cart
    with app.state.testing_session_factory.begin() as db:
        cart = db.scalar(select(Cart).where(Cart.user_id == user_id))
        if cart is None:
            cart = Cart(user_id=user_id)
            db.add(cart)
            db.flush()
        db.add(DemoPaymentSession(
            session_ref="demo-failure-cancel-test",
            user_id=user_id,
            conversation_id=conversation["id"],
            confirmation_token_hash="a" * 64,
            cart_id=cart.id,
            amount=Decimal("231.00"),
            currency="INR",
            status="created",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        ))

    failed = client.post("/api/genie/payments/demo/demo-failure-cancel-test/failure")
    assert failed.status_code == 200
    assert failed.json()["payment_session"]["status"] == "failed"
    assert client.get("/api/genie/orders").json()["items"] == []

    replay_cancel = client.post("/api/genie/payments/demo/demo-failure-cancel-test/cancel")
    assert replay_cancel.status_code == 200
    assert replay_cancel.json()["payment_session"]["status"] == "failed"

    client.post("/api/genie/auth/logout")
    other = client.post("/api/genie/auth/signup", json={
        "email": "payment-other@example.com",
        "password": "correct-horse-battery",
        "city": "Delhi",
    })
    assert other.status_code == 201
    assert client.get("/api/genie/payments/demo/demo-failure-cancel-test").status_code == 404


def test_succeeded_payment_replay_releases_transaction_before_mcp(client, monkeypatch):
    signup = client.post("/api/genie/auth/signup", json={
        "email": "payment-replay-lock@example.com",
        "password": "correct-horse-battery",
        "city": "Bengaluru",
    })
    assert signup.status_code == 201
    user_id = signup.json()["user"]["user_id"]
    conversation = client.post("/api/genie/conversations", json={}).json()
    with app.state.testing_session_factory.begin() as db:
        cart = db.scalar(select(Cart).where(Cart.user_id == user_id))
        assert cart is not None
        order = Order(
            user_id=user_id,
            status="PLACED",
            restaurant_id="R001",
            item_subtotal=Decimal("100.00"),
            delivery_fee=Decimal("0.00"),
            total=Decimal("100.00"),
            delivery_address="Replay Test Lane",
            special_instructions=None,
            eta_minutes=25,
            prep_minutes=10,
            travel_minutes=15,
        )
        db.add(order)
        db.flush()
        order_id = order.id
        db.add(DemoPaymentSession(
            session_ref="payment-replay-lock",
            user_id=user_id,
            conversation_id=conversation["id"],
            confirmation_token_hash="a" * 64,
            cart_id=cart.id,
            amount=Decimal("100.00"),
            currency="INR",
            status="succeeded",
            order_id=order_id,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        ))

    commits = []
    original_commit = Session.commit

    def tracked_commit(db):
        original_commit(db)
        commits.append(db)

    monkeypatch.setattr(Session, "commit", tracked_commit)
    commit_count_before_replay = len(commits)

    async def fake_mcp_call(_token, name, arguments=None, **kwargs):
        assert name == "view_cart"
        assert len(commits) > commit_count_before_replay
        return {"ok": True, "items": [], "total": 0}

    monkeypatch.setattr(genie_routes, "_mcp_call", fake_mcp_call)
    replay = client.post("/api/genie/payments/demo/payment-replay-lock/success")

    assert replay.status_code == 200, replay.text
    assert replay.json()["payment_session"]["status"] == "succeeded"
    assert replay.json()["order"]["id"] == order_id
    assert replay.json()["cart"]["items"] == []
    assert len(client.get("/api/genie/orders").json()["items"]) == 1


@pytest.mark.parametrize(("expired", "expected_status"), [(False, "cancelled"), (True, "expired")])
def test_conversation_refresh_reconciles_empty_cart_and_expired_checkout(client, monkeypatch, expired, expected_status):
    signup = client.post("/api/genie/auth/signup", json={
        "email": f"stale-checkout-{expired}@example.com",
        "password": "correct-horse-battery",
        "city": "Bengaluru",
        "diet": "veg",
        "delivery_address": "Stale Checkout Lane",
    })
    assert signup.status_code == 201
    user_id = signup.json()["user"]["user_id"]
    conversation = client.post("/api/genie/conversations", json={}).json()
    confirmation_id = f"stale-confirmation-{expired}"
    confirmation_hash = genie_routes.hashlib.sha256(confirmation_id.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)
    expires_at = now - timedelta(minutes=1) if expired else now + timedelta(minutes=15)
    with app.state.testing_session_factory.begin() as db:
        cart = db.scalar(select(Cart).where(Cart.user_id == user_id))
        if cart is None:
            cart = Cart(user_id=user_id)
            db.add(cart)
            db.flush()
        db.add(OrderConfirmation(
            token_hash=confirmation_hash,
            user_id=user_id,
            cart_id=cart.id,
            snapshot_hash="stale-snapshot",
            total=Decimal("231.00"),
            delivery_address="Stale Checkout Lane",
            created_at=now,
            expires_at=expires_at,
        ))
        conversation_row = db.get(GenieConversation, conversation["id"])
        conversation_row.pending_confirmation = {
            "confirmation_id": confirmation_id,
            "total": 231,
            "items": [{"dish_id": "D0001", "name": "Rice Bowl", "quantity": 1, "subtotal": 231}],
            "expires_at": expires_at.isoformat(),
            "initial_approved": False,
            "additional_approved": False,
        }
        db.add(DemoPaymentSession(
            session_ref=f"stale-payment-{expired}",
            user_id=user_id,
            conversation_id=conversation["id"],
            confirmation_token_hash=confirmation_hash,
            cart_id=cart.id,
            amount=Decimal("231.00"),
            currency="INR",
            status="created",
            expires_at=expires_at,
        ))

    async def fake_mcp_call(token, name, arguments=None, **kwargs):
        assert name == "view_cart"
        return {"ok": True, "items": [], "total": 0}

    monkeypatch.setattr(genie_routes, "_mcp_call", fake_mcp_call)
    refreshed = client.get(f"/api/genie/conversations/{conversation['id']}")
    assert refreshed.status_code == 200
    assert refreshed.json()["pending_order"] is None
    payment = client.get(f"/api/genie/payments/demo/stale-payment-{expired}")
    assert payment.status_code == 200
    assert payment.json()["payment_session"]["status"] == expected_status


@pytest.mark.parametrize("missing_additional_approval", [True, False])
def test_demo_payment_rejects_unapproved_high_value_or_changed_amount(client, monkeypatch, missing_additional_approval):
    signup = client.post("/api/genie/auth/signup", json={
        "email": f"payment-guard-{missing_additional_approval}@example.com",
        "password": "correct-horse-battery",
        "city": "Bengaluru",
        "diet": "veg",
        "default_budget": 5000,
        "delivery_address": "Payment Guard Lane",
    })
    assert signup.status_code == 201
    user_id = signup.json()["user"]["user_id"]
    conversation = client.post("/api/genie/conversations", json={}).json()
    confirmation_id = None
    with app.state.testing_session_factory.begin() as db:
        user = db.get(User, user_id)
        add_cart_item(db, user, "D0001", 21)
        preview = create_order_preview(db, user, "Payment Guard Lane", None)
        assert preview["total"] > Decimal("2000.00")
        confirmation_id = preview["confirmation_id"]
        conversation_row = db.get(GenieConversation, conversation["id"])
        conversation_row.pending_confirmation = {
            **genie_routes._json_safe(preview),
            "expires_at": preview["expires_at"].isoformat(),
            "initial_approved": True,
            "additional_approved": not missing_additional_approval,
        }
        cart = db.scalar(select(Cart).where(Cart.user_id == user_id))
        session_amount = preview["total"] if missing_additional_approval else preview["total"] + Decimal("1.00")
        session_ref = f"payment-guard-{missing_additional_approval}"
        db.add(DemoPaymentSession(
            session_ref=session_ref,
            user_id=user_id,
            conversation_id=conversation["id"],
            confirmation_token_hash=genie_routes.hashlib.sha256(confirmation_id.encode("utf-8")).hexdigest(),
            cart_id=cart.id,
            amount=session_amount,
            currency="INR",
            status="created",
            expires_at=preview["expires_at"],
        ))

    calls = []

    async def fake_mcp_call(_token, name, arguments=None, **kwargs):
        calls.append(name)
        return {"ok": False, "error": {"code": "UNEXPECTED_ORDER_PLACEMENT", "message": "Should not place."}, "_mcp_error": True}

    monkeypatch.setattr(genie_routes, "_mcp_call", fake_mcp_call)
    response = client.post(f"/api/genie/payments/demo/{session_ref}/success")
    assert response.status_code == 409
    assert calls == []
    assert client.get("/api/genie/orders").json()["items"] == []
    with app.state.testing_session_factory() as db:
        session_row = db.scalar(select(DemoPaymentSession).where(DemoPaymentSession.session_ref == session_ref))
        assert session_row.status == ("created" if missing_additional_approval else "cancelled")
        assert db.scalar(select(func.count()).select_from(Order)) == 0


def test_cart_mutation_idempotency_and_profile_rejection(client):
    signup = client.post("/api/genie/auth/signup", json={
        "email": "cart-idempotency@example.com",
        "password": "correct-horse-battery",
        "city": "Bengaluru",
        "diet": "jain",
        "allergens": ["Peanut"],
        "default_budget": 500,
    })
    assert signup.status_code == 201

    peanut = client.post(
        "/api/genie/cart/items",
        json={"dish_id": "D0001", "quantity": 1},
        headers={"Idempotency-Key": "peanut-add"},
    )
    assert peanut.status_code == 422
    assert "ALLERGEN_CONFLICT" in peanut.text

    first = client.post(
        "/api/genie/cart/items",
        json={"dish_id": "D0005", "quantity": 2},
        headers={"Idempotency-Key": "repeat-add-jeera-rice"},
    )
    assert first.status_code == 200
    assert first.json()["items"][0]["quantity"] == 2

    retry = client.post(
        "/api/genie/cart/items",
        json={"dish_id": "D0005", "quantity": 2},
        headers={"Idempotency-Key": "repeat-add-jeera-rice"},
    )
    assert retry.status_code == 200
    assert retry.json()["items"][0]["quantity"] == 2

    mismatch = client.post(
        "/api/genie/cart/items",
        json={"dish_id": "D0005", "quantity": 1},
        headers={"Idempotency-Key": "repeat-add-jeera-rice"},
    )
    assert mismatch.status_code == 409
    assert "IDEMPOTENCY_KEY_REUSED" in mismatch.text


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeProvider:
    order_id = 1

    def __init__(self):
        self.turn = 0
        self.follow_up = False

    async def stream(self, messages, tools):
        from app.ai.providers.base import CompletionChunk, ToolCallDelta
        self.turn += 1
        self.follow_up = any(row.get("role") == "user" and row.get("content") == "Track that order." for row in messages)
        if self.follow_up and self.turn == 1:
            yield CompletionChunk(tool_calls=[ToolCallDelta(0, "call-track", "track_order", json.dumps({"order_id": FakeProvider.order_id}))], finish_reason="tool_calls")
        elif self.follow_up and self.turn == 2:
            yield CompletionChunk(text="Your order is on its way through Twiggy.", finish_reason="stop")
        elif self.turn == 1:
            yield CompletionChunk(tool_calls=[ToolCallDelta(0, "call-1", "search_restaurants", json.dumps({"city": "Bengaluru", "max_budget": 3000, "vegetarian_only": True}))], finish_reason="tool_calls")
        elif self.turn == 2:
            yield CompletionChunk(tool_calls=[ToolCallDelta(0, "call-2", "get_menu", json.dumps({"restaurant_id": "R001", "veg_only": True, "max_price": 3000, "max_spice_level": 5}))], finish_reason="tool_calls")
        elif self.turn == 3:
            yield CompletionChunk(tool_calls=[ToolCallDelta(0, "call-3", "add_to_cart", json.dumps({"restaurant_id": "R001", "items": [{"dish_id": "D9001", "quantity": 1}]}))], finish_reason="tool_calls")
        elif self.turn == 4:
            yield CompletionChunk(tool_calls=[ToolCallDelta(0, "call-4", "view_cart", "{}")], finish_reason="tool_calls")
        elif self.turn == 5:
            yield CompletionChunk(tool_calls=[ToolCallDelta(0, "call-5", "preview_order", json.dumps({"delivery_address": "8 Integration Lane", "special_instructions": "Ring the bell"}))], finish_reason="tool_calls")
        else:
            yield CompletionChunk(text="I checked the cart and prepared an order preview.", finish_reason="stop")


def test_genie_cookie_login_logout_and_conversation_ownership(client):
    assert client.get("/api/genie/auth/me").status_code == 401
    alice = client.post("/api/genie/auth/signup", json={"email": "alice-genie@example.com", "password": "correct-horse-battery", "name": "Alice", "diet": "jain", "allergens": ["sesame"], "city": "Bengaluru"})
    assert alice.status_code == 201
    assert "httponly" in alice.headers["set-cookie"].casefold()
    conversation = client.post("/api/genie/conversations", json={}).json()
    assert client.get("/api/genie/auth/me").json()["diet"] == "jain"
    assert client.post("/api/genie/auth/logout").status_code == 200
    assert client.get("/api/genie/auth/me").status_code == 401

    bob = client.post("/api/genie/auth/signup", json={"email": "bob-genie@example.com", "password": "correct-horse-battery", "name": "Bob", "city": "Bengaluru"})
    assert bob.status_code == 201
    assert client.get(f"/api/genie/conversations/{conversation['id']}").status_code == 404
    client.post("/api/genie/auth/logout")
    login = client.post("/api/genie/auth/login", json={"email": "alice-genie@example.com", "password": "correct-horse-battery"})
    assert login.status_code == 200
    assert login.json()["user"]["diet"] == "jain"


def test_genie_profile_preferences_are_editable_through_cookie_session(client):
    signup = client.post("/api/genie/auth/signup", json={"email": "profile-genie@example.com", "password": "correct-horse-battery", "city": "Bengaluru"})
    assert signup.status_code == 201
    rejected = client.patch("/api/genie/profile", json={"city": "Delhi"}, headers={"Origin": "https://not-allowed.example"})
    assert rejected.status_code == 403
    response = client.patch("/api/genie/profile", json={"city": "Pune", "diet": "jain", "allergens": ["Peanut", "sesame"], "default_budget": 850, "delivery_address": "12 Garden Road"})
    assert response.status_code == 200
    assert response.json()["city"] == "Pune"
    assert response.json()["diet"] == "jain"
    assert response.json()["allergens"] == ["peanut", "sesame"]
    assert float(response.json()["default_budget"]) == 850
    assert response.json()["delivery_address"] == "12 Garden Road"


def test_genie_menu_explorer_uses_authenticated_mcp_result(client, monkeypatch):
    signup = client.post("/api/genie/auth/signup", json={"email": "menu-explorer@example.com", "password": "correct-horse-battery", "city": "Bengaluru"})
    assert signup.status_code == 201
    seen = {}

    async def fake_mcp_call(token, name, arguments=None, **kwargs):
        seen.update({"name": name, "arguments": arguments})
        return {"ok": True, "restaurant": {"id": "R001", "name": "Sample Kitchen", "is_open": True}, "dishes": [{"id": "D0001", "name": "Rice Bowl", "price": "100.00", "veg_type": "veg", "jain_friendly": True, "allergens": [], "prep_minutes": 10}]}

    monkeypatch.setattr(genie_routes, "_mcp_call", fake_mcp_call)
    response = client.get("/api/genie/restaurants/R001/menu")
    assert response.status_code == 200
    assert response.json()["dishes"][0]["id"] == "D0001"
    assert seen == {"name": "get_menu", "arguments": {"restaurant_id": "R001"}}


def test_genie_comparison_and_alternatives_are_structured(client, monkeypatch):
    signup = client.post("/api/genie/auth/signup", json={
        "email": "comparison@example.com",
        "password": "correct-horse-battery",
        "city": "Delhi",
        "diet": "jain",
        "allergens": ["Peanut"],
        "default_budget": 500,
    })
    assert signup.status_code == 201

    async def fake_mcp_call(token, name, arguments=None, **kwargs):
        if name == "get_menu":
            return {
                "ok": True,
                "restaurant": {"id": arguments["restaurant_id"], "name": "Verified Kitchen", "city": "Delhi", "cuisine": "North Indian", "rating": 4.6, "is_open": True},
                "dishes": [{"id": "D1", "name": "Jeera Rice", "price": "231.00", "veg_type": "veg", "jain_friendly": True, "allergens": [], "allergens_known": True, "spice_level": 1}],
            }
        if name == "search_restaurants":
            return {
                "ok": True,
                "restaurants": [],
                "alternatives": {
                    "has_results": False,
                    "reason_code": "BUDGET_TOO_LOW",
                    "explanation": "No verified eligible dishes were found within the requested budget.",
                    "protected_constraints": ["diet", "allergens", "city"],
                    "alternatives": [{"id": "budget_350", "label": "Try a ₹350 search budget", "type": "TEMPORARY_BUDGET", "proposed_value": 350}],
                },
            }
        raise AssertionError(name)

    monkeypatch.setattr(genie_routes, "_mcp_call", fake_mcp_call)
    comparison = client.post("/api/genie/restaurants/compare", json={"restaurant_ids": ["R001", "R002"]})
    assert comparison.status_code == 200
    assert comparison.json()["items"][0]["eligible_dish_count"] == 1
    assert comparison.json()["items"][0]["lowest_eligible_dish_price"] == 231

    alternatives = client.post("/api/genie/alternatives/search", json={"message": "Find Jain food without peanuts", "city": "Delhi", "max_budget": 300})
    assert alternatives.status_code == 200
    assert alternatives.json()["alternatives"]["reason_code"] == "BUDGET_TOO_LOW"
    assert alternatives.json()["alternatives"]["alternatives"][0]["type"] == "TEMPORARY_BUDGET"


def test_genie_preview_uses_saved_address_and_hides_confirmation_id(client, monkeypatch):
    signup = client.post("/api/genie/auth/signup", json={"email": "preview-flow@example.com", "password": "correct-horse-battery", "city": "Bengaluru", "delivery_address": "7 Test Lane"})
    assert signup.status_code == 201
    conversation = client.post("/api/genie/conversations", json={}).json()
    seen = {}

    async def fake_mcp_call(token, name, arguments=None, **kwargs):
        seen.update({"name": name, "arguments": arguments})
        return {"ok": True, "confirmation_id": "server-only-confirmation", "total": 180, "items": [{"dish_id": "D1", "name": "Dosa", "quantity": 1, "subtotal": 180}], "restaurant": {"id": "R001", "name": "Sample Kitchen"}, "delivery_address": "7 Test Lane", "eta": {"eta_minutes": 25}, "requires_additional_approval": False, "expires_at": "2099-01-01T00:00:00+00:00"}

    monkeypatch.setattr(genie_routes, "_mcp_call", fake_mcp_call)
    response = client.post(f"/api/genie/conversations/{conversation['id']}/preview")
    assert response.status_code == 200
    assert response.json()["pending_order"]["restaurant"]["name"] == "Sample Kitchen"
    assert "confirmation_id" not in response.json()["pending_order"]
    assert seen == {"name": "preview_order", "arguments": {"delivery_address": "7 Test Lane"}}
    with app.state.testing_session_factory() as db:
        persisted = db.get(GenieConversation, conversation["id"])
        assert persisted is not None
        assert persisted.pending_confirmation["confirmation_id"] == "server-only-confirmation"


def test_groq_chat_without_key_returns_clear_stream_error(client, monkeypatch):
    monkeypatch.setattr(genie_routes.settings, "groq_api_key", None)
    signup = client.post("/api/genie/auth/signup", json={"email": "missing-groq@example.com", "password": "correct-horse-battery", "city": "Pune"})
    assert signup.status_code == 201
    conversation = client.post("/api/genie/conversations", json={}).json()
    response = client.post(f"/api/genie/conversations/{conversation['id']}/chat", json={"message": "Find lunch"})
    assert response.status_code == 200
    assert "GROQ_API_KEY" in response.text
    assert "event: error" in response.text


@pytest.mark.anyio
async def test_genie_stream_to_real_mcp_and_separate_high_value_approvals(client, monkeypatch):
    """Groq is scripted, while MCP HTTP, auth, confirmation, Elicitation, and placement are real."""
    session_factory = app.state.testing_session_factory
    with session_factory.begin() as db:
        db.add(Dish(id="D9001", restaurant_id="R001", name="Large Celebration Thali", veg_type="veg", jain_friendly=True, spice_level=2, allergens=[], allergens_known=True, price="2501.00", prep_minutes=25, rating=4.9))
        db.add(Dish(id="D9002", restaurant_id="R001", name="Peanut Chicken Thali", veg_type="nonveg", jain_friendly=False, spice_level=4, allergens=["peanut"], allergens_known=True, price="299.00", prep_minutes=20, rating=4.1))

    mcp_app = create_app(create_server())
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    mcp_settings = __import__("mcp_server.app.core.config", fromlist=["settings"]).settings
    old_url = mcp_settings.mcp_public_url
    old_backend_url = genie_routes.settings.mcp_public_url
    mcp_settings.mcp_public_url = f"http://127.0.0.1:{port}/mcp"
    genie_routes.settings.mcp_public_url = mcp_settings.mcp_public_url
    monkeypatch.setattr(mcp_auth, "SessionLocal", session_factory)
    monkeypatch.setattr(genie_routes, "SessionLocal", session_factory)
    monkeypatch.setattr(genie_routes, "GroqChatProvider", FakeProvider)
    monkeypatch.setattr(genie_routes.settings, "groq_api_key", "test-only-key")

    mcp_server = uvicorn.Server(uvicorn.Config(mcp_app, host="127.0.0.1", port=port, log_level="error", lifespan="on"))
    thread = threading.Thread(target=mcp_server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if mcp_server.started:
                break
            time.sleep(0.05)
        assert mcp_server.started

        signup = client.post("/api/genie/auth/signup", json={"email": "genie-e2e@example.com", "password": "correct-horse-battery", "name": "Genie User", "city": "Bengaluru", "diet": "veg", "allergens": ["Peanut"], "default_budget": 3000, "delivery_address": "8 Integration Lane"})
        assert signup.status_code == 201, signup.text
        assert "token" not in signup.json()
        assert "httponly" in signup.headers["set-cookie"].casefold()
        assert signup.json()["user"]["diet"] == "veg"
        assert signup.json()["user"]["allergens"] == ["peanut"]
        session_token = client.cookies.get(genie_routes.settings.genie_cookie_name)
        over_request_budget = await genie_routes._budget_check_add(session_token, {"restaurant_id": "R001", "items": [{"dish_id": "D9001", "quantity": 1}]}, Decimal("2000"))
        assert over_request_budget["error"]["code"] == "REQUEST_BUDGET_EXCEEDED"
        assert (await genie_routes._mcp_call(session_token, "view_cart"))["items"] == []
        created = client.post("/api/genie/conversations", json={})
        assert created.status_code == 201, created.text
        conversation_id = created.json()["id"]

        chat = client.post(f"/api/genie/conversations/{conversation_id}/chat", json={"message": "Order a spicy vegetarian celebration thali under ₹3000."})
        assert chat.status_code == 200
        assert "event: order_preview" in chat.text
        assert "2501" in chat.text
        assert "place_order" not in chat.text
        conversation = client.get(f"/api/genie/conversations/{conversation_id}").json()
        ordering_operation = next(row["operation_id"] for row in conversation["messages"] if row.get("role") == "user" and row.get("text", "").startswith("Order a spicy"))
        assert len(ordering_operation) == 36
        assert next(row for row in conversation["messages"] if row.get("role") == "assistant" and row.get("operation_id") == ordering_operation)
        assert conversation["pending_order"]["requires_additional_approval"] is True
        assert conversation["pending_order"]["initial_approved"] is False
        assert conversation["cart"]["items"][0]["dish_id"] == "D9001"
        assert "confirmation_id" not in conversation["pending_order"]
        tool_names = [item["name"] for item in conversation["tool_calls"]]
        assert tool_names[:5] == ["search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order"]
        assert all(item["operation_id"] == ordering_operation for item in conversation["tool_calls"][:5])
        menu_record = next(item for item in conversation["tool_calls"] if item["name"] == "get_menu")
        assert [dish["id"] for dish in menu_record["result"]["dishes"]] == ["D9001"]
        with session_factory() as db:
            stored = db.get(GenieConversation, conversation_id)
            assert stored is not None
            history = stored.provider_history
            tool_message = next(row for row in history if row.get("role") == "assistant" and row.get("tool_calls"))
            assert tool_message["tool_calls"][0]["id"] == "call-1"
            assert any(row.get("role") == "tool" and row.get("tool_call_id") == "call-1" for row in history)

        first_approval = client.post(f"/api/genie/conversations/{conversation_id}/confirm", json={"stage": "initial"})
        assert first_approval.status_code == 200, first_approval.text
        assert first_approval.json()["needs_additional_approval"] is True
        repeated_first_approval = client.post(f"/api/genie/conversations/{conversation_id}/confirm", json={"stage": "initial"})
        assert repeated_first_approval.status_code == 409
        with session_factory() as db:
            assert db.scalar(select(func.count()).select_from(DemoPaymentSession)) == 0
            assert db.scalar(select(func.count()).select_from(Order)) == 0
            pending_record = db.scalar(select(OrderConfirmation))
            assert pending_record is not None and pending_record.consumed_at is None

        placed = client.post(f"/api/genie/conversations/{conversation_id}/confirm", json={"stage": "additional"})
        assert placed.status_code == 200, placed.text
        assert placed.json()["payment_session"]["status"] == "created"
        payment_ref = placed.json()["payment_session"]["session_ref"]
        paid = client.post(f"/api/genie/payments/demo/{payment_ref}/success")
        assert paid.status_code == 200, paid.text
        assert paid.json()["order"]["status"] == "PLACED"
        assert float(paid.json()["order"]["total"]) == 2501.0
        assert paid.json()["cart"]["items"] == []
        FakeProvider.order_id = paid.json()["order"]["id"]
        replay = client.post(f"/api/genie/payments/demo/{payment_ref}/success")
        assert replay.status_code == 200
        assert replay.json()["order"]["id"] == paid.json()["order"]["id"]
        with session_factory() as db:
            assert db.scalar(select(func.count()).select_from(Order)) == 1
            pending_record = db.scalar(select(OrderConfirmation))
            assert pending_record.consumed_at is not None
            assert pending_record.approved_at is not None
            assert pending_record.high_value_approved_at is not None

        history = client.get(f"/api/genie/conversations/{conversation_id}").json()
        assert sum(call["name"] == "place_order" for call in history["tool_calls"]) == 1
        assert history["pending_order"] is None
        assert any(item["name"] == "place_order" and item["status"] == "success" for item in history["tool_calls"])
        tracking = client.post(f"/api/genie/conversations/{conversation_id}/chat", json={"message": "Track that order."})
        assert tracking.status_code == 200 and "Your order is on its way" in tracking.text
        history = client.get(f"/api/genie/conversations/{conversation_id}").json()
        assert any(item["name"] == "track_order" and item["status"] == "success" for item in history["tool_calls"])
        tracking_operation = next(row["operation_id"] for row in history["messages"] if row.get("role") == "user" and row.get("text") == "Track that order.")
        assert next(item for item in history["tool_calls"] if item["name"] == "track_order")["operation_id"] == tracking_operation

        assert client.patch("/api/genie/profile", json={"default_budget": 6000}).status_code == 200
        added = client.post("/api/genie/cart/items", json={"dish_id": "D9001", "quantity": 1})
        assert added.status_code == 200 and added.json()["items"][0]["quantity"] == 1
        line_id = added.json()["items"][0]["id"]
        changed = client.patch(f"/api/genie/cart/items/{line_id}", json={"quantity": 2})
        assert changed.status_code == 200 and changed.json()["items"][0]["quantity"] == 2
        removed = client.delete(f"/api/genie/cart/items/{line_id}")
        assert removed.status_code == 200 and removed.json()["items"] == []
        client.post("/api/genie/cart/items", json={"dish_id": "D9001", "quantity": 1})
        cleared = client.delete("/api/genie/cart")
        assert cleared.status_code == 200 and cleared.json()["items"] == []
    finally:
        mcp_server.should_exit = True
        thread.join(timeout=5)
        mcp_settings.mcp_public_url = old_url
        genie_routes.settings.mcp_public_url = old_backend_url
