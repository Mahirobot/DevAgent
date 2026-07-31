"""Run ruff (and optionally pylint) over source files, via the sandbox, and fold
the results into `Finding`-shaped dicts.
"""

from __future__ import annotations

import json

from devagent.models import Severity
from devagent.sandbox import SandboxResult, run_in_sandbox

_RUFF_BLOCKER_CODES = {"E999"}  # syntax errors
_PYLINT_SEVERITY_MAP = {
    "fatal": Severity.blocker,
    "error": Severity.blocker,
    "warning": Severity.warning,
    "refactor": Severity.warning,
    "convention": Severity.nit,
}


def run_static_analysis(files: dict[str, str], use_pylint: bool = False) -> dict:
    """Run ruff (and, if requested, pylint) over `files` inside the sandbox.

    Args:
        files: mapping of relative filename -> source text. These are written
            into an isolated temp directory; nothing outside it is touched.
        use_pylint: also run pylint and merge its findings in.

    Returns:
        {"findings": [Finding-shaped dict, ...]}
    """
    filenames = list(files.keys())
    findings: list[dict] = []

    ruff_result = run_in_sandbox(
        ["ruff", "check", "--output-format=json", *filenames], files
    )
    findings.extend(_parse_ruff_output(ruff_result, filenames))

    if use_pylint:
        pylint_result = run_in_sandbox(
            ["pylint", "--output-format=json", *filenames], files
        )
        findings.extend(_parse_pylint_output(pylint_result, filenames))

    return {"findings": findings}


def _relativize(path: str, known_filenames: list[str]) -> str:
    """Map an absolute path a tool reported (inside the sandbox temp dir) back to
    the relative filename we originally handed it."""
    normalized = path.replace("\\", "/")
    for name in known_filenames:
        if normalized.endswith(name.replace("\\", "/")):
            return name
    return path


def _parse_ruff_output(result: SandboxResult, filenames: list[str]) -> list[dict]:
    if result.timed_out:
        return [_timeout_finding("ruff")]
    if not result.stdout.strip():
        return []
    try:
        violations = json.loads(result.stdout)
    except json.JSONDecodeError:
        return []

    findings = []
    for v in violations:
        code = v.get("code") or ""
        location = v.get("location") or {}
        fix = v.get("fix") or {}
        severity = Severity.blocker if code in _RUFF_BLOCKER_CODES else Severity.warning
        findings.append(
            {
                "file": _relativize(v.get("filename", ""), filenames),
                "line": location.get("row"),
                "severity": severity.value,
                "title": f"{code}: {v.get('name', 'ruff-violation')}",
                "explanation": v.get("message", ""),
                "suggested_fix": fix.get("message"),
                "source": "ruff",
            }
        )
    return findings


def _parse_pylint_output(result: SandboxResult, filenames: list[str]) -> list[dict]:
    if result.timed_out:
        return [_timeout_finding("pylint")]
    if not result.stdout.strip():
        return []
    try:
        messages = json.loads(result.stdout)
    except json.JSONDecodeError:
        return []

    findings = []
    for m in messages:
        severity = _PYLINT_SEVERITY_MAP.get(m.get("type", ""), Severity.warning)
        findings.append(
            {
                "file": _relativize(m.get("path", ""), filenames),
                "line": m.get("line"),
                "severity": severity.value,
                "title": f"{m.get('message-id', '')}: {m.get('symbol', 'pylint-violation')}",
                "explanation": m.get("message", ""),
                "suggested_fix": None,
                "source": "pylint",
            }
        )
    return findings


def _timeout_finding(tool_name: str) -> dict:
    return {
        "file": "",
        "line": None,
        "severity": Severity.warning.value,
        "title": f"{tool_name} timed out",
        "explanation": f"{tool_name} did not finish within the sandbox timeout.",
        "suggested_fix": None,
        "source": tool_name,
    }
