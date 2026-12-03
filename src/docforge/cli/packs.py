"""Commands that list and inspect the installed domain packs."""

from __future__ import annotations

import typer
from rich.markup import escape
from rich.table import Table

from docforge.cli.common import call_api, console


def _render_list(result) -> None:
    table = Table(title="Domain Packs")
    table.add_column("Pack", style="bold")
    table.add_column("Version")
    table.add_column("Doc types", style="cyan")
    table.add_column("Source")
    for pack in result.context["packs"]:
        table.add_row(
            pack["name"],
            pack["version"],
            ", ".join(pack["doc_types"]),
            escape(pack["source"] + (f" ({pack['detail']})" if pack["detail"] else "")),
        )
    console.print(table)
    console.print(
        f"\n[dim]{len(result.context['packs'])} pack(s). "
        "Project packs take precedence over installed and built-in packs.[/dim]\n"
    )


def _render_show(result) -> None:
    pack = result.context["packs"][0]
    console.print(f"[bold]{pack['name']}[/bold] {pack['version']} — {escape(pack['description'])}")
    console.print(f"Source: {escape(pack['source'])}")
    console.print(f"Doc types: {', '.join(pack['doc_types'])}")
    if pack.get("default_doc_type"):
        console.print(f"Default doc type: {pack['default_doc_type']}")
    if pack.get("resources"):
        console.print(f"Resources: {pack['resources']}")
    console.print("\n[bold]Files[/bold]")
    for name in pack["files"]:
        console.print(f"  {escape(name)}")
    console.print()


def register(packs_app: typer.Typer) -> None:
    """Attach the two commands; kept here so the CLI module stays small."""

    @packs_app.callback(invoke_without_command=True)
    def packs(
        ctx: typer.Context,
        json_output: bool = typer.Option(
            False, "--json", help="Emit one structured JSON result"
        ),
    ):
        "List the installed domain packs, their versions, doc types and source."
        if ctx.invoked_subcommand is not None:
            return
        result = call_api("packs", json_output)
        _render_list(result)

    @packs_app.command("show")
    def show(
        name: str = typer.Argument(..., help="Pack name"),
        json_output: bool = typer.Option(
            False, "--json", help="Emit one structured JSON result"
        ),
    ):
        "Print every file of one pack."
        result = call_api("packs", json_output, name=name)
        _render_show(result)
