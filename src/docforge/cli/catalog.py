"""``docforge catalog``: the catalog of example repositories behind the DocForge site's Examples page."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape

from docforge.cli.common import console

catalog_app = typer.Typer(help="Check and update the catalog of example repositories (the DocForge site's Examples page).")
CATALOG = Path("catalog") / "catalog.json"


def _known_types() -> set:
    from docforge.catalog.reference import load_reference

    return set(load_reference()["types"])


@catalog_app.command("check")
def catalog_check(catalog: Path = typer.Argument(CATALOG, help="The catalog file")):
    "Validate the catalog against its schema and the installed document types."
    from docforge.catalog.catalog import check_catalog

    problems = check_catalog(catalog, known_types=_known_types())
    for problem in problems:
        console.print(f"[red]{escape(problem)}[/red]")
    if problems:
        raise typer.Exit(code=1)
    console.print("[green]The catalog is valid.[/green]")


@catalog_app.command("add")
def catalog_add(
    entry: Path = typer.Argument(..., help="A released repository's catalog-entry.json"),
    catalog: Path = typer.Option(CATALOG, "--catalog", help="The catalog file (run in the DocForge repository)"),
    repository: Optional[str] = typer.Option(None, "--repository", help="Repository URL"),
    site_url: Optional[str] = typer.Option(None, "--site-url", help="Published site URL"),
    version: Optional[str] = typer.Option(None, "--version", help="Release version, e.g. v1.0.0"),
    release_url: Optional[str] = typer.Option(None, "--release-url", help="Release page URL"),
    published_at: Optional[str] = typer.Option(None, "--published-at", help="Release date, YYYY-MM-DD"),
):
    "Add or replace a released repository in the catalog; an unreleased entry is refused."
    from docforge.catalog.catalog import CatalogError, add_entry

    try:
        added = add_entry(
            catalog,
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
        raise typer.Exit(code=1) from None
    console.print(f"[green]Listed {escape(added['name'])} {escape(added['release']['version'])}.[/green]")


@catalog_app.command("reference")
def catalog_reference(
    docs: Path = typer.Option(Path("docs"), "--docs", help="DocForge's docs folder"),
    write: bool = typer.Option(False, "--write", help="Rewrite the packaged reference.json"),
):
    "Extract the type pages' text from DocForge's docs (maintainers; run in the DocForge repository)."
    from docforge.catalog.reference import (
        REFERENCE_FILE,
        build_reference,
        load_reference,
        write_reference,
    )

    if write:
        console.print(f"Wrote {escape(str(write_reference(docs)))}")
        return
    if not REFERENCE_FILE.is_file() or build_reference(docs) != load_reference():
        console.print("[red]reference.json is out of date; run `docforge catalog reference --write`.[/red]")
        raise typer.Exit(code=1)
    console.print("[green]reference.json matches the docs.[/green]")
