from types import SimpleNamespace as NS

import pytest

from app.ai.providers.groq_provider import GroqChatProvider
from app.core.config import settings


class FakeStream:
    def __init__(self):
        self.closed = False

    def __aiter__(self):
        async def values():
            yield NS(choices=[NS(delta=NS(content="hello", tool_calls=None), finish_reason=None)], usage=None)
            yield NS(choices=[NS(delta=NS(content=None, tool_calls=[NS(index=0, id="c1", function=NS(name="search_restaurants", arguments='{"city":'))]), finish_reason=None)], usage=None)
            yield NS(choices=[NS(delta=NS(content=None, tool_calls=[NS(index=0, id=None, function=NS(name=None, arguments='"Pune"}'))]), finish_reason="tool_calls")], usage=None)
            yield NS(choices=[], usage=NS(prompt_tokens=11, completion_tokens=7, total_tokens=18, prompt_tokens_details=NS(cached_tokens=3)))
        return values()

    async def close(self):
        self.closed = True


class FakeCompletions:
    def __init__(self):
        self.response = FakeStream()

    async def create(self, **kwargs):
        self.kwargs = kwargs
        return self.response


class FakeClient:
    def __init__(self):
        self.chat = NS(completions=FakeCompletions())


@pytest.mark.anyio
async def test_stream_accumulates_text_tool_argument_deltas_and_usage():
    client = FakeClient()
    provider = GroqChatProvider(client)
    chunks = [chunk async for chunk in provider.stream([{"role": "user", "content": "find food"}], [])]
    assert "".join(chunk.text for chunk in chunks) == "hello"
    deltas = [call for chunk in chunks for call in chunk.tool_calls]
    assert "".join(call.arguments for call in deltas) == '{"city":"Pune"}'
    assert deltas[0].name == "search_restaurants"
    assert chunks[-1].usage == {"input_tokens": 11, "output_tokens": 7, "total_tokens": 18, "cached_tokens": 3}
    assert client.chat.completions.kwargs["parallel_tool_calls"] is False
    assert client.chat.completions.kwargs["model"] == settings.groq_model
    assert client.chat.completions.response.closed is True


def test_missing_groq_key_fails_before_provider_request(monkeypatch):
    monkeypatch.setattr(settings, "groq_api_key", None)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        GroqChatProvider()


def test_client_uses_configured_groq_endpoint_timeout_and_retry_budget(monkeypatch):
    monkeypatch.setattr(settings, "groq_api_key", "test-only-key")
    monkeypatch.setattr(settings, "groq_base_url", "https://api.groq.com/openai/v1")
    monkeypatch.setattr(settings, "groq_timeout_seconds", 17)
    monkeypatch.setattr(settings, "groq_max_retries", 3)
    provider = GroqChatProvider()
    assert str(provider.client.base_url).startswith("https://api.groq.com/openai/v1")
    assert provider.client.timeout == 17
    assert provider.client.max_retries == 3
