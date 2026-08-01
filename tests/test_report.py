"""Report -> Markdown contains the severity headers and test summary."""

from __future__ import annotations

from devagent.models import Finding, GeneratedTest, Report, Severity, TestRunResult
from devagent.report import has_blocking_findings, to_markdown


def _sample_report() -> Report:
    return Report(
        summary="One blocker, one warning, one nit.",
        findings=[
            Finding(
                file="f.py",
                line=1,
                severity=Severity.blocker,
                title="sql injection",
                explanation="raw string formatting into a query",
                suggested_fix="use parameterized queries",
                source="agent",
            ),
            Finding(
                file="f.py",
                line=5,
                severity=Severity.warning,
                title="broad except",
                explanation="bare except swallows errors",
                source="ruff",
            ),
            Finding(
                file="f.py",
                line=9,
                severity=Severity.nit,
                title="missing docstring",
                explanation="add one",
                source="agent",
            ),
        ],
        generated_tests=[GeneratedTest(target="foo", code="def test_foo():\n    assert True\n")],
        test_run=TestRunResult(passed=2, failed=1, errors=0, output="...pytest output..."),
    )


def test_markdown_contains_severity_headers():
    md = to_markdown(_sample_report())
    assert "### Blockers (1)" in md
    assert "### Warnings (1)" in md
    assert "### Nits (1)" in md


def test_markdown_contains_test_summary_and_generated_test_code():
    md = to_markdown(_sample_report())
    assert "Passed: 2" in md
    assert "Failed: 1" in md
    assert "Errors: 0" in md
    assert "```python" in md
    assert "def test_foo" in md


def test_markdown_handles_no_findings_and_no_test_run():
    report = Report(summary="Clean.", findings=[], generated_tests=[], test_run=None)
    md = to_markdown(report)
    assert "No findings." in md
    assert "Generated tests were not executed." in md


def test_has_blocking_findings():
    assert has_blocking_findings(_sample_report()) is True
    clean = Report(summary="ok", findings=[])
    assert has_blocking_findings(clean) is False
