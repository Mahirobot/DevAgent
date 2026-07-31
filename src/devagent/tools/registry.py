"""Tool schemas (provider-agnostic) and dispatch table.

`TOOLS` is the only catalogue of capabilities the LLM is ever told about, and
`dispatch` is the only way a tool call is executed. The model can never invoke
anything beyond these three functions, and none of them accept an arbitrary shell
command -- see `devagent/sandbox.py` for the execution boundary itself.
"""

from __future__ import annotations

from devagent.tools.parse_code import parse_code
from devagent.tools.run_tests import run_generated_tests
from devagent.tools.static_analysis import run_static_analysis

TOOLS: list[dict] = [
    {
        "name": "parse_code",
        "description": (
            "Parse Python source and list its functions/classes with signatures "
            "and line spans. Deterministic and read-only -- never executes code."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Filesystem path to read (used if 'source' is omitted).",
                },
                "source": {
                    "type": "string",
                    "description": "Raw Python source to parse directly.",
                },
            },
        },
    },
    {
        "name": "run_static_analysis",
        "description": (
            "Run ruff (and optionally pylint) over one or more source files inside "
            "a sandboxed subprocess and return lint findings."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "files": {
                    "type": "object",
                    "description": "Mapping of relative filename -> full source text.",
                    "additionalProperties": {"type": "string"},
                },
                "use_pylint": {
                    "type": "boolean",
                    "description": "Also run pylint and merge its findings in.",
                    "default": False,
                },
            },
            "required": ["files"],
        },
    },
    {
        "name": "run_generated_tests",
        "description": (
            "Run pytest against generated test source plus the file under test, "
            "inside a sandboxed subprocess, and return pass/fail/error counts."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "test_code": {"type": "string", "description": "The pytest source to run."},
                "target_filename": {
                    "type": "string",
                    "description": "Filename to give the file under test inside the sandbox.",
                },
                "target_source": {
                    "type": "string",
                    "description": "Source of the file under test.",
                },
                "test_filename": {
                    "type": "string",
                    "description": "Filename to give the test file inside the sandbox.",
                    "default": "test_generated.py",
                },
            },
            "required": ["test_code", "target_filename", "target_source"],
        },
    },
]

_DISPATCH_TABLE = {
    "parse_code": lambda args: {"symbols": parse_code(**args)},
    "run_static_analysis": lambda args: run_static_analysis(**args),
    "run_generated_tests": lambda args: {"test_run": run_generated_tests(**args)},
}


def dispatch(name: str, arguments: dict) -> dict:
    """Execute a registered tool call and return a JSON-serializable dict.

    Never raises: unknown tool names or bad arguments come back as an
    `{"error": ...}` dict so the agent loop can feed the failure back to the model
    as a normal tool result instead of crashing the whole review.
    """
    handler = _DISPATCH_TABLE.get(name)
    if handler is None:
        return {"error": f"unknown tool: {name}"}
    try:
        return handler(arguments)
    except Exception as exc:  # noqa: BLE001 - deliberately broad: tool results must not crash the loop
        return {"error": str(exc)}
