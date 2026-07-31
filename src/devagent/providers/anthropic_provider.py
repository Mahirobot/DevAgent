"""Anthropic Messages API provider, using native tool use."""

from __future__ import annotations

import os

import anthropic

from devagent.providers.base import ChatResponse, ToolCall

DEFAULT_MODEL = "claude-sonnet-5"
DEFAULT_MAX_TOKENS = 4096


class AnthropicProvider:
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        api_key: str | None = None,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> None:
        self._client = anthropic.Anthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))
        self._model = model
        self._max_tokens = max_tokens

    def chat(self, system: str, messages: list[dict], tools: list[dict]) -> ChatResponse:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=self._max_tokens,
            system=system,
            messages=_to_anthropic_messages(messages),
            tools=_to_anthropic_tools(tools),
        )
        return _from_anthropic_response(response)


def _to_anthropic_tools(tools: list[dict]) -> list[dict]:
    return [
        {"name": t["name"], "description": t["description"], "input_schema": t["parameters"]}
        for t in tools
    ]


def _to_anthropic_messages(messages: list[dict]) -> list[dict]:
    """Convert the provider-agnostic history into Anthropic's content-block shape.

    Anthropic requires each tool_result to live inside a "user" message that
    follows the assistant's tool_use message, so consecutive "tool" entries are
    merged into a single user message with multiple tool_result blocks.
    """
    out: list[dict] = []
    for msg in messages:
        role = msg["role"]
        if role == "user":
            out.append({"role": "user", "content": msg["content"]})
        elif role == "assistant":
            content: list[dict] = []
            if msg.get("content"):
                content.append({"type": "text", "text": msg["content"]})
            for call in msg.get("tool_calls", []):
                content.append(
                    {
                        "type": "tool_use",
                        "id": call["id"],
                        "name": call["name"],
                        "input": call["arguments"],
                    }
                )
            out.append({"role": "assistant", "content": content})
        elif role == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": msg["tool_call_id"],
                "content": msg["content"],
            }
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        else:
            raise ValueError(f"unknown message role: {role!r}")
    return out


def _from_anthropic_response(response) -> ChatResponse:
    text: str | None = None
    tool_calls: list[ToolCall] = []
    for block in response.content:
        if block.type == "text":
            text = (text or "") + block.text
        elif block.type == "tool_use":
            tool_calls.append({"id": block.id, "name": block.name, "arguments": block.input})
    return {"text": text, "tool_calls": tool_calls, "stop_reason": response.stop_reason}
