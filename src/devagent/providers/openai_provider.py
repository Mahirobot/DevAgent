"""OpenAI Chat Completions provider, using native function-calling."""

from __future__ import annotations

import json
import os

import openai

from devagent.providers.base import ChatResponse, ToolCall

DEFAULT_MODEL = "gpt-4o"


class OpenAIProvider:
    def __init__(self, model: str = DEFAULT_MODEL, api_key: str | None = None) -> None:
        self._client = openai.OpenAI(api_key=api_key or os.environ.get("OPENAI_API_KEY"))
        self._model = model

    def chat(self, system: str, messages: list[dict], tools: list[dict]) -> ChatResponse:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "system", "content": system}, *_to_openai_messages(messages)],
            tools=_to_openai_tools(tools),
        )
        return _from_openai_response(response)


def _to_openai_tools(tools: list[dict]) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["parameters"],
            },
        }
        for t in tools
    ]


def _to_openai_messages(messages: list[dict]) -> list[dict]:
    out: list[dict] = []
    for msg in messages:
        role = msg["role"]
        if role == "user":
            out.append({"role": "user", "content": msg["content"]})
        elif role == "assistant":
            entry: dict = {"role": "assistant", "content": msg.get("content")}
            if msg.get("tool_calls"):
                entry["tool_calls"] = [
                    {
                        "id": call["id"],
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": json.dumps(call["arguments"]),
                        },
                    }
                    for call in msg["tool_calls"]
                ]
            out.append(entry)
        elif role == "tool":
            out.append(
                {"role": "tool", "tool_call_id": msg["tool_call_id"], "content": msg["content"]}
            )
        else:
            raise ValueError(f"unknown message role: {role!r}")
    return out


def _from_openai_response(response) -> ChatResponse:
    message = response.choices[0].message
    tool_calls: list[ToolCall] = [
        {
            "id": call.id,
            "name": call.function.name,
            "arguments": json.loads(call.function.arguments or "{}"),
        }
        for call in (message.tool_calls or [])
    ]
    return {
        "text": message.content,
        "tool_calls": tool_calls,
        "stop_reason": response.choices[0].finish_reason,
    }
