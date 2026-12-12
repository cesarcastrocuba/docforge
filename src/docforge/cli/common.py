"""Shared state and helpers for the DocForge commands."""

from __future__ import annotations

from pathlib import Path
from typing import NoReturn, Optional

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from docforge.ingest.profile import ProfileDrift
from docforge.models.document import ValidationReport
from docforge.project import ProjectNotFoundError, require_project_root

app = typer.Typer(
    name="docforge",
    help="Deterministic document processing, compilation, validation, and publishing toolkit.",
)
console = Console()

def fail(message: str) -> NoReturn:
    """Print an error meant for the end user and stop without a traceback."""
    console.print(f"[red bold]Error:[/red bold] {escape(message)}")
    raise typer.Exit(code=1)


def project_root() -> Path:
    try:
        return require_project_root()
    except ProjectNotFoundError as error:
        fail(str(error))
        raise  # unreachable, keeps type checkers happy


def print_issues(report: ValidationReport) -> None:
    table = Table(title="Validation Issues")
    table.add_column("Level", style="bold")
    table.add_column("Rule", style="cyan")
    table.add_column("Message")

    for issue in report.issues:
        color = "red" if issue.level == "error" else "yellow"
        table.add_row(
            f"[{color}]{issue.level.upper()}[/{color}]",
            issue.rule,
            escape(issue.message),
        )

    console.print(table)


def print_profile_drift(drift: Optional[ProfileDrift]) -> None:
    """Warn, without failing, when profile.md no longer matches the ingested sources."""
    if drift is None:
        return
    if drift.error is not None:
        console.print(
            f"[yellow bold]Warning:[/yellow bold] Could not compare "
            f"{escape(str(drift.profile_path))}: {escape(drift.error)}\n"
        )
        return
    if not drift.has_drift:
        return

    console.print(
        f"[yellow bold]Warning:[/yellow bold] {escape(str(drift.profile_path))} "
        "is out of date with the ingested sources:"
    )
    for label, paths in (
        ("changed", drift.changed),
        ("new", drift.new),
        ("disappeared", drift.disappeared),
    ):
        for path in paths:
            console.print(f"  [yellow]{label}:[/yellow] {escape(path)}")
    console.print("[dim]Update profile.md so it matches the current sources.[/dim]\n")


def call_api(command: str, json_output: bool, **kwargs):
    """Run the shared operation, rendering exactly one envelope in JSON mode."""
    import json

    from docforge import api

    try:
        result = getattr(api, command)(**kwargs)
    except api.DocforgeError as error:
        if not json_output:
            if command == "publish" and error.code != "project_not_found":
                console.print(
                    f"[red bold]Cannot publish:[/red bold] {escape(error.message)}"
                )
                raise typer.Exit(code=1) from None
            if (
                command == "diagram"
                and kwargs.get("draft") == "import"
                and error.code != "file_not_found"
            ):
                typer.echo(f"Error: {error.message}", err=True)
                raise typer.Exit(code=1) from None
            fail(error.message)
        result = api.Result(
            command=command.replace("_", "-"),
            ok=False,
            problems=[
                api.Problem(code=error.code, severity="error", message=error.message)
            ],
        )
    if json_output:
        typer.echo(json.dumps(result.model_dump(mode="json"), ensure_ascii=False))
        raise typer.Exit(code=0 if result.ok else 1)
    return result
