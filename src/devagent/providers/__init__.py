"""LLM provider abstraction: select a backend behind one common interface."""

from __future__ import annotations

from devagent.providers.base import ChatResponse, LLMProvider, ToolCall

__all__ = ["ChatResponse", "LLMProvider", "ToolCall", "get_provider"]


def get_provider(
    name: str, model: str | None = None, api_key: str | None = None
) -> LLMProvider:
    """Construct a provider by name ("anthropic" or "openai")."""
    if name == "anthropic":
        from devagent.providers.anthropic_provider import DEFAULT_MODEL, AnthropicProvider

        return AnthropicProvider(model=model or DEFAULT_MODEL, api_key=api_key)
    if name == "openai":
        from devagent.providers.openai_provider import DEFAULT_MODEL, OpenAIProvider

        return OpenAIProvider(model=model or DEFAULT_MODEL, api_key=api_key)
    raise ValueError(f"unknown provider: {name!r}")
