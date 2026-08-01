"""Typer CLI entrypoint for DevAgent."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from devagent import agent
from devagent.providers import get_provider
from devagent.report import has_blocking_findings, render_console, to_markdown

app = typer.Typer(
    help="DevAgent: an LLM agent that reviews code, generates tests, and runs static analysis."
)
console = Console()


@app.callback()
def main() -> None:
    """DevAgent: an LLM agent that reviews code, generates tests, and runs static analysis."""


@app.command()
def review(
    path: Path | None = typer.Argument(
        None, help="Path to a Python file to review. Omit this if using --diff."
    ),
    diff: Path | None = typer.Option(
        None, "--diff", help="Path to a unified diff file to review instead of a single file."
    ),
    provider: str = typer.Option(
        "anthropic", "--provider", help="LLM provider to use: anthropic | openai."
    ),
    model: str | None = typer.Option(
        None, "--model", help="Override the default model for the chosen provider."
    ),
    pylint: bool = typer.Option(
        False, "--pylint", help="Also run pylint (in addition to ruff) during static analysis."
    ),
    as_json: bool = typer.Option(
        False, "--json", help="Emit the raw JSON report instead of the console view."
    ),
    as_md: bool = typer.Option(
        False, "--md", help="Emit a Markdown report instead of the console view."
    ),
) -> None:
    """Review a Python file or a Git diff and print a structured report.

    Exits non-zero if the report contains any `blocker` finding, so this can
    gate CI.
    """
    if (path is None) == (diff is None):
        console.print("[red]Provide exactly one of PATH or --diff.[/red]")
        raise typer.Exit(code=2)

    llm = get_provider(provider, model=model)

    if diff is not None:
        diff_text = diff.read_text(encoding="utf-8")
        report = agent.review_diff(llm, diff_text, diff_path=str(diff), use_pylint=pylint)
    else:
        report = agent.review_file(llm, str(path), use_pylint=pylint)

    if as_json:
        typer.echo(report.model_dump_json(indent=2))
    elif as_md:
        typer.echo(to_markdown(report))
    else:
        render_console(report, console)

    if has_blocking_findings(report):
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
