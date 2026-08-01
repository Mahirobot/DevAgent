"""Render a Report as a rich console view or a Markdown string (for PR comments)."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from devagent.models import Report, Severity

_SEVERITY_ORDER = [Severity.blocker, Severity.warning, Severity.nit]
_SEVERITY_STYLE = {
    Severity.blocker: "bold red",
    Severity.warning: "bold yellow",
    Severity.nit: "bold blue",
}


def has_blocking_findings(report: Report) -> bool:
    return any(f.severity == Severity.blocker for f in report.findings)


def _location(finding) -> str:
    return f"{finding.file}:{finding.line}" if finding.line is not None else finding.file


def to_markdown(report: Report) -> str:
    lines: list[str] = ["# DevAgent Review", "", report.summary, "", "## Findings", ""]

    if not report.findings:
        lines.append("No findings.")
    else:
        for severity in _SEVERITY_ORDER:
            group = [f for f in report.findings if f.severity == severity]
            if not group:
                continue
            lines.append(f"### {severity.value.capitalize()}s ({len(group)})")
            lines.append("")
            for finding in group:
                lines.append(
                    f"- **{_location(finding)}** — {finding.title} _(source: {finding.source})_"
                )
                lines.append(f"  {finding.explanation}")
                if finding.suggested_fix:
                    lines.append(f"  _Suggested fix: {finding.suggested_fix}_")
            lines.append("")

    lines.append("## Generated Tests")
    lines.append("")
    if not report.generated_tests:
        lines.append("No tests were generated.")
    else:
        for test in report.generated_tests:
            lines.append(f"#### `{test.target}`")
            lines.append("")
            lines.append("```python")
            lines.append(test.code.rstrip("\n"))
            lines.append("```")
            lines.append("")

    lines.append("## Test Run")
    lines.append("")
    if report.test_run is None:
        lines.append("Generated tests were not executed.")
    else:
        tr = report.test_run
        lines.append(f"- Passed: {tr.passed}")
        lines.append(f"- Failed: {tr.failed}")
        lines.append(f"- Errors: {tr.errors}")
        lines.append("")
        lines.append("<details><summary>Raw pytest output</summary>")
        lines.append("")
        lines.append("```")
        lines.append(tr.output.rstrip("\n"))
        lines.append("```")
        lines.append("")
        lines.append("</details>")

    return "\n".join(lines) + "\n"


def render_console(report: Report, console: Console | None = None) -> None:
    console = console or Console()
    console.print(Panel(report.summary, title="DevAgent Review"))

    if not report.findings:
        console.print("[green]No findings.[/green]")
    else:
        for severity in _SEVERITY_ORDER:
            group = [f for f in report.findings if f.severity == severity]
            if not group:
                continue
            table = Table(
                title=f"{severity.value.capitalize()}s ({len(group)})",
                title_style=_SEVERITY_STYLE[severity],
                show_lines=True,
            )
            table.add_column("Location")
            table.add_column("Title")
            table.add_column("Explanation")
            table.add_column("Source")
            for finding in group:
                table.add_row(
                    _location(finding), finding.title, finding.explanation, finding.source
                )
            console.print(table)

    if report.generated_tests:
        console.print(f"[bold]Generated tests:[/bold] {len(report.generated_tests)}")
        for test in report.generated_tests:
            console.print(Panel(test.code, title=test.target, border_style="cyan"))

    if report.test_run is not None:
        tr = report.test_run
        console.print(
            f"[bold]Test run:[/bold] passed={tr.passed} failed={tr.failed} errors={tr.errors}"
        )
    else:
        console.print("[dim]Generated tests were not executed.[/dim]")
