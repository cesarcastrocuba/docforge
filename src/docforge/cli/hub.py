"""``docforge hub``: the catalog and portal of the example repositories (phase 21c)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape

from docforge.cli.common import console

hub_app = typer.Typer(help="Build and check the DocForge hub: the catalog and portal of the example repositories.")


def _known_types() -> set:
    from docforge.hub.reference import load_reference

    return set(load_reference()["types"])


@hub_app.command("check")
def hub_check(hub: Path = typer.Argument(Path("."), help="Hub repository")):
    "Validate catalog/catalog.json against its schema and the installed document types."
    from docforge.hub.catalog import check_catalog

    from docforge.lock import lock_problems

    problems = lock_problems(hub) + check_catalog(hub / "catalog" / "catalog.json", known_types=_known_types())
    for problem in problems:
        console.print(f"[red]{escape(problem)}[/red]")
    if problems:
        raise typer.Exit(code=1)
    console.print("[green]The catalog is valid.[/green]")


@hub_app.command("add")
def hub_add(
    entry: Path = typer.Argument(..., help="A released repository's catalog-entry.json"),
    hub: Path = typer.Option(Path("."), "--hub", help="Hub repository"),
    repository: Optional[str] = typer.Option(None, "--repository", help="Repository URL"),
    site_url: Optional[str] = typer.Option(None, "--site-url", help="Published site URL"),
    version: Optional[str] = typer.Option(None, "--version", help="Release version, e.g. v1.0.0"),
    release_url: Optional[str] = typer.Option(None, "--release-url", help="Release page URL"),
    published_at: Optional[str] = typer.Option(None, "--published-at", help="Release date, YYYY-MM-DD"),
):
    "Add or replace a released repository in the catalog; an unreleased entry is refused."
    from docforge.hub.catalog import CatalogError, add_entry

    try:
        added = add_entry(
            hub / "catalog" / "catalog.json",
            entry,
            repository=repository,
            site_url=site_url,
            version=version,
            release_url=release_url,
            published_at=published_at,
            known_types=_known_types(),
        )
    except CatalogError as error:
        console.print(f"[red]{escape(str(error))}[/red]")
        raise typer.Exit(code=1)
    console.print(f"[green]Listed {escape(added['name'])} {escape(added['release']['version'])}.[/green]")


@hub_app.command("build")
def hub_build(hub: Path = typer.Argument(Path("."), help="Hub repository")):
    "Write the hub's Quarto pages from the catalog; then run `quarto render`."
    from docforge.hub.build import hub_build as run
    from docforge.hub.catalog import CatalogError

    try:
        run(hub, log=lambda line: console.print(escape(line)))
    except CatalogError as error:
        console.print(f"[red]{escape(str(error))}[/red]")
        raise typer.Exit(code=1)


@hub_app.command("reference")
def hub_reference(
    docs: Path = typer.Option(Path("docs"), "--docs", help="DocForge's docs folder"),
    write: bool = typer.Option(False, "--write", help="Rewrite the packaged reference.json"),
):
    "Extract the type pages' text from DocForge's docs (maintainers; run in the DocForge repository)."
    from docforge.hub.reference import REFERENCE_FILE, build_reference, load_reference, write_reference

    if write:
        console.print(f"Wrote {escape(str(write_reference(docs)))}")
        return
    if not REFERENCE_FILE.is_file() or build_reference(docs) != load_reference():
        console.print("[red]reference.json is out of date; run `docforge hub reference --write`.[/red]")
        raise typer.Exit(code=1)
    console.print("[green]reference.json matches the docs.[/green]")
