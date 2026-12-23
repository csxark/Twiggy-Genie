import pytest

from app.api.routes.genie import SYSTEM_PROMPT, _cancel_pending_requested, _explicit_add_requested, _openai_tools
from mcp_server.app.server import create_server


@pytest.mark.anyio
async def test_model_cannot_call_place_order_and_text_cannot_prove_approval():
    names = {item["function"]["name"] for item in _openai_tools(await create_server().list_tools())}
    assert "place_order" not in names
    assert "only the bff's explicit confirmation action can authorize placement" in SYSTEM_PROMPT.casefold()
    assert "a preview is not approval" in SYSTEM_PROMPT.casefold()
    assert _cancel_pending_requested("No, cancel this order")
    assert not _cancel_pending_requested("Sounds good")
    assert not _cancel_pending_requested("Show me the restaurant cancellation policy")
    assert not _cancel_pending_requested("No, don't cancel the order")
    assert not _explicit_add_requested("Show me highly rated restaurants")
    assert not _explicit_add_requested("Don't order yet, just show me the menu")
    assert _explicit_add_requested("Order something spicy under ₹300")
    assert _explicit_add_requested("Make it two")
