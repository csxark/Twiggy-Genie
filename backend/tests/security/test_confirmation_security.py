from app.models import OrderConfirmation
from app.services.confirmation import _validate_state, ConfirmationError, requires_additional_approval
from datetime import timedelta
from app.models import utcnow


def test_expired_and_consumed_confirmation_states_are_rejected():
    expired = OrderConfirmation(expires_at=utcnow() - timedelta(seconds=1))
    try:
        _validate_state(expired)
        raise AssertionError("expired confirmation accepted")
    except ConfirmationError as error:
        assert error.code == "CONFIRMATION_EXPIRED"
    consumed = OrderConfirmation(expires_at=utcnow() + timedelta(minutes=1), consumed_at=utcnow())
    try:
        _validate_state(consumed)
        raise AssertionError("consumed confirmation accepted")
    except ConfirmationError as error:
        assert error.code == "CONFIRMATION_ALREADY_USED"


def test_threshold_and_second_approval_boundary():
    assert requires_additional_approval("2000.00") is False
    assert requires_additional_approval("2000.01") is True


def test_user_can_cancel_pending_approval_before_placement(client):
    from app.main import app
    from app.models import GenieConversation

    signed_up = client.post("/api/genie/auth/signup", json={"email": "security-cancel@example.com", "password": "correct-horse-battery", "name": "Cancel"})
    assert signed_up.status_code == 201
    created = client.post("/api/genie/conversations", json={})
    conversation_id = created.json()["id"]
    with app.state.testing_session_factory.begin() as db:
        conversation = db.get(GenieConversation, conversation_id)
        conversation.pending_confirmation = {"confirmation_id": "server-only", "total": 2100, "initial_approved": True, "additional_approved": False}
    client.post(f"/api/genie/conversations/{conversation_id}/chat", json={"message": "No, cancel this order."})
    with app.state.testing_session_factory() as db:
        assert db.get(GenieConversation, conversation_id).pending_confirmation is None
    rejected = client.post(f"/api/genie/conversations/{conversation_id}/confirm", json={"stage": "additional"})
    assert rejected.status_code == 409


def test_cart_change_clears_genie_pending_approval(client, monkeypatch):
    from app.main import app
    from app.models import GenieConversation
    import app.api.routes.genie as genie_routes

    signup = client.post("/api/genie/auth/signup", json={"email": "security-cart-change@example.com", "password": "correct-horse-battery", "name": "Cart"})
    user_id = signup.json()["user"]["user_id"]
    conversation_id = client.post("/api/genie/conversations", json={}).json()["id"]
    with app.state.testing_session_factory.begin() as db:
        db.get(GenieConversation, conversation_id).pending_confirmation = {"confirmation_id": "server-only", "total": 900, "initial_approved": False}
    monkeypatch.setattr(genie_routes, "SessionLocal", app.state.testing_session_factory)
    genie_routes._persist_tool(user_id, conversation_id, {"name": "add_to_cart", "result": {"ok": True}}, clear_pending=True)
    with app.state.testing_session_factory() as db:
        assert db.get(GenieConversation, conversation_id).pending_confirmation is None
