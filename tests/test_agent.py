"""Agent loop tests against a mocked provider. No real API calls are made."""

from __future__ import annotations

import json

import pytest

from devagent.agent import MAX_JSON_RETRIES, MAX_STEPS, run_agent
from devagent.models import Report

VALID_REPORT = {
    "summary": "Looks fine, one nit.",
    "findings": [
        {
            "file": "f.py",
            "line": 1,
            "severity": "nit",
            "title": "missing docstring",
            "explanation": "add one",
            "suggested_fix": None,
            "source": "agent",
        }
    ],
    "generated_tests": [{"target": "add", "code": "def test_add():\n    assert True\n"}],
    "test_run": {"passed": 1, "failed": 0, "errors": 0, "output": "1 passed"},
}


class ScriptedProvider:
    """A fake LLMProvider that replays a fixed sequence of ChatResponse dicts."""

    def __init__(self, script):
        self._script = list(script)
        self.calls: list[tuple] = []

    def chat(self, system, messages, tools):
        self.calls.append((system, [dict(m) for m in messages], tools))
        if not self._script:
            raise AssertionError("provider script exhausted")
        return self._script.pop(0)


def test_agent_dispatches_tool_call_and_returns_report():
    script = [
        {
            "text": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "name": "parse_code",
                    "arguments": {"source": "def add(a, b):\n    return a + b\n"},
                }
            ],
            "stop_reason": "tool_use",
        },
        {"text": json.dumps(VALID_REPORT), "tool_calls": [], "stop_reason": "end_turn"},
    ]
    provider = ScriptedProvider(script)

    report = run_agent(provider, "Review this file.")

    assert isinstance(report, Report)
    assert report.summary == "Looks fine, one nit."
    assert len(provider.calls) == 2

    _, second_call_messages, _ = provider.calls[1]
    tool_messages = [m for m in second_call_messages if m["role"] == "tool"]
    assert len(tool_messages) == 1
    assert tool_messages[0]["tool_call_id"] == "call_1"

    dispatched_result = json.loads(tool_messages[0]["content"])
    assert dispatched_result["symbols"][0]["name"] == "add"


def test_agent_retries_on_invalid_json_then_succeeds():
    script = [
        {"text": "not valid json", "tool_calls": [], "stop_reason": "end_turn"},
        {"text": json.dumps(VALID_REPORT), "tool_calls": [], "stop_reason": "end_turn"},
    ]
    provider = ScriptedProvider(script)

    report = run_agent(provider, "Review this file.")

    assert report.summary == "Looks fine, one nit."
    assert len(provider.calls) == 2


def test_agent_raises_after_exhausting_json_retries():
    script = [{"text": "still not json", "tool_calls": [], "stop_reason": "end_turn"}] * (
        MAX_JSON_RETRIES + 1
    )
    provider = ScriptedProvider(script)

    with pytest.raises(RuntimeError):
        run_agent(provider, "Review this file.")


def test_agent_raises_after_max_steps_of_tool_calls():
    tool_call_response = {
        "text": None,
        "tool_calls": [{"id": "call_x", "name": "parse_code", "arguments": {"source": "x = 1"}}],
        "stop_reason": "tool_use",
    }
    script = [tool_call_response] * MAX_STEPS
    provider = ScriptedProvider(script)

    with pytest.raises(RuntimeError):
        run_agent(provider, "Review this file.")
