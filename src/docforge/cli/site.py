"""``docforge init-repo`` and ``docforge site``: example repositories (platform O)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape

from docforge.cli.common import console

site_app = typer.Typer(help="Build and check the site and downloads of an example repository.")


def init_repo(
    path: Path = typer.Argument(..., help="Folder of the new repository"),
    family: str = typer.Option("architecture", "--family", help="architecture, career or decks"),
    title: Optional[str] = typer.Option(None, "--title", help="Repository title"),
    summary: Optional[str] = typer.Option(None, "--summary", help="One-sentence summary"),
    ref: Optional[str] = typer.Option(None, "--ref", help="DocForge git ref to pin in docforge.lock"),
    holder: str = typer.Option("the contributors", "--holder", help="Copyright holder for LICENSE-CODE"),
    force: bool = typer.Option(False, "--force", help="Write into a folder that is not empty"),
):
    "Write a new example repository: cases, licences, Quarto site, CI and release workflows."
    from docforge.site.template import TemplateError
    from docforge.site.template import init_repo as write

    try:
        written = write(path, family=family, title=title, summary=summary, ref=ref, holder=holder, force=force)
    except TemplateError as error:
        console.print(f"[red]{escape(str(error))}[/red]")
        raise typer.Exit(code=1) from None
    for item in written:
        console.print(f"  ✓ {escape(str(item))}")
    console.print(f"[green]Repository ready at {escape(str(path))}.[/green] Add cases under cases/.")


@site_app.command("build")
def site_build(
    repo: Path = typer.Argument(Path("."), help="Example repository"),
    release_url: Optional[str] = typer.Option(
        None, "--release-url", help="Base URL of the release assets the pages link to"
    ),
    documents_only: bool = typer.Option(
        False, "--documents-only", help="Build and validate the documents; write no downloads or pages"
    ),
):
    "Build every document, then the downloads (manifest, checksums, zips) and the Quarto pages."
    from docforge.site.build import SiteError
    from docforge.site.build import site_build as run

    try:
        summary = run(repo, release_url=release_url, documents_only=documents_only,
                      log=lambda line: console.print(escape(line)))
    except SiteError as error:
        console.print(f"[red]{escape(str(error))}[/red]")
        raise typer.Exit(code=1) from None
    console.print(
        "[green]" + ", ".join(f"{value} {name}" for name, value in summary.items()) + "[/green]"
    )


@site_app.command("read-edition")
def site_read_edition(
    repo: Path = typer.Argument(Path("."), help="Example repository, after docforge site build"),
    output: Path = typer.Argument(..., help="New folder for the edition (the read branch's content)"),
    tag: str = typer.Option("", "--tag", help="Release tag the edition belongs to"),
    site: Optional[str] = typer.Option(
        None, "--site", help="Website with the downloads; default from GITHUB_REPOSITORY"
    ),
):
    "Write the GitHub edition: each document as Markdown with its diagrams, a README per case."
    from docforge.site.read_edition import ReadEditionError, site_url, write_edition

    try:
        pages = write_edition(repo.resolve(), output.resolve(), tag, site_url() if site is None else site)
    except ReadEditionError as error:
        console.print(f"[red]{escape(str(error))}[/red]")
        raise typer.Exit(code=1) from None
    console.print(f"[green]{pages} documents written to {escape(str(output))}.[/green]")


@site_app.command("check")
def site_check(
    repo: Path = typer.Argument(Path("."), help="Example repository"),
    release_url: Optional[str] = typer.Option(None, "--release-url", help="Base URL the pages link to"),
):
    "Check every download against the manifest and every download link on the pages."
    from docforge.site.check import site_check as run

    problems = run(repo, release_url=release_url)
    for problem in problems:
        console.print(f"[red]{escape(problem)}[/red]")
    if problems:
        raise typer.Exit(code=1)
    console.print("[green]Every download opens and matches the manifest; every link resolves.[/green]")


@site_app.command("audit")
def site_audit(
    folder: Path = typer.Argument(Path("_site"), help="Rendered site folder"),
    no_canonical: bool = typer.Option(
        False, "--no-canonical", help="Skip the canonical URL and og:title checks (a site without site-url)"
    ),
):
    "Check the HTML structure and search metadata of every rendered page: one h1, no skipped heading level, lang, title, description, canonical, og:title, image alt."
    from docforge.design.html_audit import audit_site

    if not folder.is_dir():
        console.print(f"[red]{escape(str(folder))} is not a folder; render the site first.[/red]")
        raise typer.Exit(code=1)
    problems = audit_site(folder, canonical=not no_canonical)
    for problem in problems:
        console.print(f"[red]{escape(problem)}[/red]")
    if problems:
        console.print(f"[red]{len(problems)} problems.[/red]")
        raise typer.Exit(code=1)
    pages = sum(1 for _ in folder.rglob("*.html"))
    console.print(f"[green]{pages} pages: one h1 each, headings in order, search metadata present.[/green]")


@site_app.command("coverage")
def site_coverage(repo: Path = typer.Argument(Path("."), help="Example repository")):
    "List the document types, diagram types, styles and icon packs the examples of the repository's family show; fail on a gap."
    from docforge.site.coverage import coverage, report

    result = coverage(repo)
    console.print(escape(report(result)))
    if not result.ok:
        console.print("[red]Some items have no example and are not pending in coverage.yaml.[/red]")
        raise typer.Exit(code=1)
    console.print("[green]Every item has an example or is pending in coverage.yaml.[/green]")


@site_app.command("clean")
def site_clean(repo: Path = typer.Argument(Path("."), help="Example repository")):
    "Remove the generated site/ folder."
    from docforge.site.build import SITE

    target = Path(repo) / SITE
    if target.is_dir():
        shutil.rmtree(target)
    console.print(f"Removed {escape(str(target))}")


@site_app.command("chrome")
def site_chrome(
    folder: Optional[Path] = typer.Argument(
        None, help="Rendered site folder (default: the one Quarto names to a post-render command)"
    ),
):
    "Write the Handbook site chrome (sidebar, phone bars, table scrollers, search index) and the search metadata Quarto leaves out (og:url, og:type, JSON-LD, sitemap dates) into rendered pages."
    from docforge.design.seo import apply_seo
    from docforge.design.web import apply_chrome, post_render_dir

    target = folder or post_render_dir()
    if target is None:
        console.print("[red]Name the rendered site folder, e.g. _site.[/red]")
        raise typer.Exit(code=1)
    if not target.is_dir():
        console.print(f"[red]{escape(str(target))} is not a folder.[/red]")
        raise typer.Exit(code=1)
    changed = apply_chrome(target)
    console.print(f"Site chrome written into {changed} pages of {escape(str(target))}.")
    tagged = apply_seo(target)
    console.print(f"Search metadata written into {tagged} pages of {escape(str(target))}.")
