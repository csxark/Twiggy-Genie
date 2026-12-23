import json

import pytest

from app.ai.providers.base import CompletionChunk, ToolCallDelta
from evaluation.provider import DeterministicProvider


@pytest.mark.anyio
async def test_deterministic_provider_clarifies_ambiguous_request_without_tools():
    provider = DeterministicProvider()
    messages = [{"role": "system", "content": "Authenticated profile (hard restrictions): {\"diet\": \"veg\", \"allergens\": [], \"city\": \"Delhi\"}"}, {"role": "user", "content": "something nice"}]
    chunks = [chunk async for chunk in provider.stream(messages, [])]
    assert chunks == [CompletionChunk(text="What dish or cuisine would you prefer?", finish_reason="stop")]


@pytest.mark.anyio
async def test_deterministic_provider_uses_tool_results_for_real_mcp_ids_and_quantity():
    provider = DeterministicProvider()
    messages = [{"role": "system", "content": "Authenticated profile (hard restrictions): {\"diet\": \"nonveg\", \"allergens\": [], \"city\": \"Mumbai\"}"}, {"role": "user", "content": "chicken biryani for two"}]
    search = [chunk async for chunk in provider.stream(messages, [])][0].tool_calls[0]
    assert search.name == "search_restaurants"
    messages += [{"role": "assistant", "content": None, "tool_calls": [{"id": search.id, "type": "function", "function": {"name": search.name, "arguments": search.arguments}}]}, {"role": "tool", "tool_call_id": search.id, "content": json.dumps({"restaurants": [{"id": "R17"}]})}]
    menu = [chunk async for chunk in provider.stream(messages, [])][0].tool_calls[0]
    assert menu.name == "get_menu" and json.loads(menu.arguments) == {"restaurant_id": "R17"}
    messages += [{"role": "assistant", "content": None, "tool_calls": [{"id": menu.id, "type": "function", "function": {"name": menu.name, "arguments": menu.arguments}}]}, {"role": "tool", "tool_call_id": menu.id, "content": json.dumps({"dishes": [{"id": "D5", "restaurant_id": "R17", "name": "Biryani"}]})}]
    add = [chunk async for chunk in provider.stream(messages, [])][0].tool_calls[0]
    assert add.name == "add_to_cart"
    assert json.loads(add.arguments)["items"] == [{"dish_id": "D5", "quantity": 2}]
