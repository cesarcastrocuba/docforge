"""``docforge data check``: the mapping of a draft's data files before a build."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.markup import escape
from rich.table import Table

from docforge.cli.common import call_api, console

data_app = typer.Typer(help="Check the data files a draft declares.")


@data_app.command("check")
def check_data(
    target: Path = typer.Argument(..., help="Draft file or document folder"),
    json_output: bool = typer.Option(False, "--json", help="Emit one structured JSON result"),
):
    "Show each data file, sheet, rows and columns, and the column problems, before a build."
    result = call_api("data_check", json_output, target=target)
    entries = result.data.get("data", [])
    if not entries:
        console.print("[yellow]The draft declares no data files.[/yellow]")
    else:
        table = Table(title=f"Data of the {result.data.get('doc_type') or 'draft'}")
        table.add_column("Name", style="cyan")
        table.add_column("File")
        table.add_column("Sheet")
        table.add_column("Rows", justify="right")
        table.add_column("Columns")
        for entry in entries:
            table.add_row(
                entry["name"],
                escape(entry["file"]),
                escape(entry["sheet"] or "-"),
                "-" if entry["rows"] is None else str(entry["rows"]),
                escape(", ".join(entry["columns"])),
            )
        console.print(table)
    for problem in result.problems:
        where = f"line {problem.line}: " if problem.line else ""
        console.print(f"[red]{problem.code}[/red] {where}{escape(problem.message)}")
    if not result.ok:
        raise typer.Exit(code=1)
    if entries and not result.problems:
        console.print("[green bold]Every data file maps to the document type.[/green bold]")
