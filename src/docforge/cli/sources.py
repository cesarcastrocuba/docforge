"""Commands that inspect the source registry and citation checks."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape
from rich.table import Table

from docforge.cli.common import call_api, console, print_issues

sources_app = typer.Typer(help="List source registries and check citations.")


@sources_app.command("list")
def list_sources(
    target: Optional[Path] = typer.Argument(
        None, help="Draft file or directory; defaults to the project registry"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Show the merged source registry and how often each source is cited."
    result = call_api("sources", json_output, target=target, check=False)
    rows = result.data["sources"]
    if not rows:
        console.print("[yellow]No sources registered.[/yellow]")
        if not result.ok:
            raise typer.Exit(code=1)
        return
    table = Table(title="Sources")
    table.add_column("ID", style="cyan")
    table.add_column("Title", style="bold")
    table.add_column("Publisher")
    table.add_column("Year")
    table.add_column("Used", justify="right")
    table.add_column("Origin")
    for row in rows:
        table.add_row(
            row["id"],
            escape(row["title"]),
            escape(row["publisher"]),
            row["date"][:4],
            str(row["used"]),
            row["origin"],
        )
    console.print(table)
    if result.problems:
        print_issues(result.context["report"])
    if not result.ok:
        raise typer.Exit(code=1)


@sources_app.command("check")
def check_sources(
    target: Optional[Path] = typer.Argument(
        None, help="Draft file or directory; defaults to the project registry"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Check citation ids, retired ids, source files and unused draft sources."
    result = call_api("sources", json_output, target=target, check=True)
    if result.problems:
        print_issues(result.context["report"])
    if not result.ok:
        raise typer.Exit(code=1)
    if not result.problems:
        console.print("[green bold]All citations and sources are valid.[/green bold]")
