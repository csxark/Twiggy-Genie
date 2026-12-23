from __future__ import annotations

from collections.abc import AsyncIterator

from openai import APIConnectionError, APITimeoutError, AsyncOpenAI, RateLimitError

from app.ai.providers.base import CompletionChunk, ToolCallDelta
from app.core.config import settings


class GroqChatProvider:
    """OpenAI-compatible Groq Chat Completions stream adapter."""
    def __init__(self, client: AsyncOpenAI | None = None):
        if client is None:
            if not settings.groq_api_key:
                raise RuntimeError("GROQ_API_KEY is not configured on the server")
            client = AsyncOpenAI(api_key=settings.groq_api_key, base_url=settings.groq_base_url, timeout=settings.groq_timeout_seconds, max_retries=settings.groq_max_retries)
        self.client = client

    async def stream(self, messages: list[dict], tools: list[dict]) -> AsyncIterator[CompletionChunk]:
        # GPT-OSS 120B does not support parallel tool calls on Groq.
        response = await self.client.chat.completions.create(model=settings.groq_model, messages=messages, tools=tools, tool_choice="auto", parallel_tool_calls=False, max_tokens=settings.groq_max_tokens, stream=True, stream_options={"include_usage": True})
        try:
            async for chunk in response:
                text = ""
                calls: list[ToolCallDelta] = []
                finish = None
                usage = None
                if chunk.choices:
                    choice = chunk.choices[0]
                    delta = choice.delta
                    text = delta.content or "" if isinstance(delta.content, str) else ""
                    for item in delta.tool_calls or []:
                        function = item.function
                        calls.append(ToolCallDelta(index=item.index, id=item.id, name=function.name, arguments=function.arguments or ""))
                    finish = choice.finish_reason
                if chunk.usage is not None:
                    details = getattr(chunk.usage, "prompt_tokens_details", None)
                    usage = {"input_tokens": chunk.usage.prompt_tokens, "output_tokens": chunk.usage.completion_tokens, "total_tokens": chunk.usage.total_tokens, "cached_tokens": getattr(details, "cached_tokens", 0) or 0}
                yield CompletionChunk(text=text, tool_calls=calls, finish_reason=finish, usage=usage)
        except (APITimeoutError, APIConnectionError, RateLimitError):
            raise
        finally:
            await response.close()
