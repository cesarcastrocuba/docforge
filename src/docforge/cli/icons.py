"""``docforge icons``: list, inspect and sync the optional icon packs."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape
from rich.table import Table

from docforge.cli.common import call_api, console


icons_app = typer.Typer(
    help="List, inspect and sync the optional cloud icon packs (never committed)."
)


def _print_terms(terms: str) -> None:
    if terms.strip():
        console.print(escape(terms.strip()))
        console.print()


@icons_app.command("sync")
def icons_sync(
    pack: str = typer.Argument(..., help="Pack to sync: azure, aws, gcp, k8s or generic"),
    from_archive: Optional[Path] = typer.Option(
        None, "--from", help="Read this zip instead of downloading the vendor archive"
    ),
    release: Optional[str] = typer.Option(
        None, "--release", help="Release name to store the icons under (default: the pack's)"
    ),
    accept_terms: bool = typer.Option(
        False, "--accept-terms", help="Accept the vendor's terms for this pack"
    ),
    json_output: bool = typer.Option(False, "--json", help="Emit one structured JSON result"),
):
    "Download one icon pack into the cache and extract only its indexed icons."
    result = call_api(
        "icons_sync",
        json_output,
        pack=pack,
        source=from_archive,
        release=release,
        accept_terms=accept_terms,
    )
    data = result.data
    _print_terms(data["terms"])
    if data.get("changed"):
        console.print(
            f"[green bold]Synced[/green bold] pack '{data['pack']}' release "
            f"{data['release']}: {data['icons']} icons, {data['png']} PNG fallbacks "
            f"in {escape(data['cache'])}"
        )
    elif data.get("icons"):
        console.print(
            f"[green]Pack '{data['pack']}' release {data['release']} is already synced[/green] "
            f"({data['icons']} icons in {escape(data['cache'])})"
        )
    for problem in result.problems:
        console.print(f"[yellow bold]Warning:[/yellow bold] {escape(problem.message)}")


@icons_app.command("list")
def icons_list(
    pack: Optional[str] = typer.Argument(None, help="Only this pack"),
    search: Optional[str] = typer.Option(None, "--search", help="Filter by id, title, alias or technology"),
    json_output: bool = typer.Option(False, "--json", help="Emit one structured JSON result"),
):
    "List the indexed icons and say which ones are synced."
    result = call_api("icons_list", json_output, pack=pack, search=search)
    rows = result.data["icons"]
    if not rows:
        console.print("[yellow]No icon matches.[/yellow]")
        return
    table = Table(title="Icon packs")
    table.add_column("Id", style="cyan")
    table.add_column("Title")
    if pack is None:
        table.add_column("Pack", style="magenta")
    table.add_column("Synced", justify="center")
    for row in rows:
        cells = [row["id"], escape(row["title"])]
        if pack is None:
            cells.append(row["pack"])
        cells.append("[green]yes[/green]" if row["synced"] else "[dim]no[/dim]")
        table.add_row(*cells)
    console.print(table)


@icons_app.command("status")
def icons_status(
    json_output: bool = typer.Option(False, "--json", help="Emit one structured JSON result"),
):
    "Show the cache path, the synced releases and the terms accepted."
    result = call_api("icons_status", json_output)
    data = result.data
    table = Table(title=f"Icon cache: {data['cache']}")
    table.add_column("Pack", style="cyan")
    table.add_column("Release")
    table.add_column("Synced releases")
    table.add_column("Icons", justify="right")
    table.add_column("Terms", justify="center")
    for row in data["packs"]:
        releases = ", ".join(row["releases"]) or "-"
        terms = (
            "[green]bundled[/green]"
            if row["committed"]
            else "[green]accepted[/green]"
            if row["terms_accepted"]
            else "[dim]not accepted[/dim]"
        )
        table.add_row(
            row["name"],
            row["release"],
            escape(releases),
            str(row["icon_count"]),
            terms,
        )
    console.print(table)


@icons_app.command("show")
def icons_show(
    icon_id: str = typer.Argument(..., help="Icon id, such as azure/aks or generic/user"),
    json_output: bool = typer.Option(False, "--json", help="Emit one structured JSON result"),
):
    "Show the resolved files, title, pack and release of one icon."
    result = call_api("icons_show", json_output, icon_id=icon_id)
    data = result.data
    console.print(f"[bold]{escape(data['id'])}[/bold]  {escape(data['title'])}")
    console.print(f"Pack:    {data['pack']}  release {data['release']}")
    console.print(f"SVG:     {escape(data['svg'])}")
    console.print(f"PNG:     {escape(data['png']) if data['png'] else '-'}")
    console.print(f"SHA-256: {data['sha256']}")
    console.print(f"Size:    {data['width']:g} x {data['height']:g}")
