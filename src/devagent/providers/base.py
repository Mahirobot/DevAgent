"""Provider-agnostic interface the agent loop talks to.

Every provider normalizes its native API into this shape so `agent.py` never
branches on which LLM backend is in use.
"""

from __future__ import annotations

from typing import Protocol, TypedDict


class ToolCall(TypedDict):
    id: str
    name: str
    arguments: dict


class ChatResponse(TypedDict):
    text: str | None
    tool_calls: list[ToolCall]
    stop_reason: str


class LLMProvider(Protocol):
    def chat(self, system: str, messages: list[dict], tools: list[dict]) -> ChatResponse:
        """Send one turn to the model and return a normalized response.

        `messages` is a provider-agnostic conversation history, each entry one of:
          - {"role": "user", "content": str}
          - {"role": "assistant", "content": str | None, "tool_calls": [ToolCall, ...]}
          - {"role": "tool", "tool_call_id": str, "name": str, "content": str}

        `tools` is the TOOLS catalogue from `devagent.tools.registry`
        (each entry: `{"name", "description", "parameters"}`).
        """
        ...
