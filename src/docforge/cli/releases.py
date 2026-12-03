"""Commands that publish drafts and report what has been released."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape
from rich.table import Table


from docforge.cli.common import call_api, console, fail, print_issues


def publish(
    target_path: Path = typer.Argument(..., help="Draft file or directory to publish"),
    domain: Optional[str] = typer.Option(
        None, "--domain", "-d", help="Domain category (default: the draft's doc_type)"
    ),
    notes: Optional[str] = typer.Option(None, "--notes", "-n", help="Release notes"),
    force: bool = typer.Option(
        False, "--force", help="Publish even if identical to the latest version"
    ),
    share: bool = typer.Option(
        False, "--share", help="Also write clean copies for sending under share/"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Publish validated draft and artifacts to immutable versioned directory (v1, v2...)."
    result = call_api(
        "publish",
        json_output,
        target=target_path,
        domain=domain,
        notes=notes,
        force=force,
        share=share,
    )
    if not result.ok:
        print_issues(result.context["report"])
        console.print(
            "[red bold]Cannot publish: the document has validation errors.[/red bold]"
        )
        raise typer.Exit(code=1)
    release_dir = result.context["directory"]
    console.print(
        f"\n[green bold]✓ Successfully published release to:[/green bold] {release_dir}\n"
    )


def release(
    slug: str = typer.Argument(
        ..., help="Job offer slug under workspace/curriculum and workspace/cover_letter"
    ),
    notes: Optional[str] = typer.Option(None, "--notes", "-n", help="Release notes"),
    force: bool = typer.Option(
        False, "--force", help="Publish even if identical to the latest version"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Build, validate and publish the CV and cover letter together, or publish neither."
    result = call_api("release", json_output, slug=slug, notes=notes, force=force)
    for problem in result.problems:
        if problem.code in ("plugin_warning", "render_warning"):
            console.print(
                f"[yellow bold]Warning:[/yellow bold] {escape(problem.message)}"
            )
    if not result.ok:
        if result.context.get("build_failures"):
            for failure in result.context["build_failures"]:
                console.print(f"[red]✗ Build failed:[/red] {escape(failure)}")
            fail(
                "Release aborted: both documents must build before anything is published."
            )
        for draft, report in result.context["invalid"]:
            console.print(
                f"\n[bold]Validation failed for:[/bold] {draft.relative_to(result.context['root']).as_posix()}"
            )
            print_issues(report)
        fail(
            "Release aborted: both documents must pass validation before anything is published."
        )
    console.print(f"[green bold]✓ Released '{slug}' (both documents):[/green bold]")
    for directory in result.context["directories"]:
        console.print(f"  {directory.relative_to(result.context['root']).as_posix()}")
    console.print()


def status(
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Show each application's latest release and whether its build is stale."
    result = call_api("status", json_output)
    if not result.context["rows"]:
        console.print("[yellow]No application drafts found under workspace/.[/yellow]")
        return
    table = Table(title="Application Status")
    table.add_column("Domain", style="cyan")
    table.add_column("Offer", style="bold")
    table.add_column("Latest release", style="green")
    table.add_column("Build", style="magenta")
    table.add_column("Last sent")
    table.add_column("Application state")
    for domain, offer, latest, state, last in result.context["rows"]:
        table.add_row(
            domain,
            offer,
            latest,
            state,
            escape(last.get("sent", "")),
            escape(last.get("status", "")),
        )
    console.print(table)
    for diagnostic in result.context["diagnostics"]:
        console.print(f"[red]{escape(diagnostic)}[/red]")


def diff_versions(
    slug: str = typer.Argument(...),
    before: str = typer.Argument(...),
    after: str = typer.Argument(...),
    domain: Optional[str] = typer.Option(
        None, "--domain", help="curriculum or cover_letter; default: both"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Show unified, read-only differences between published draft versions."
    result = call_api("diff", json_output, slug=slug, a=before, b=after, domain=domain)
    for output in result.context["outputs"]:
        console.print(
            output,
            markup=False,
            highlight=False,
            end="" if output.endswith("\n") else "\n",
        )


def verify(
    target: str = typer.Argument(..., help="Job offer slug or release directory to verify"),
    version: Optional[str] = typer.Option(None, "--version", "-v", help="Release version (e.g. v1)"),
    domain: Optional[str] = typer.Option(None, "--domain", "-d", help="Domain category (curriculum, proposal, etc.)"),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    """Rebuild a published version in a temporary directory and verify against manifest.json."""
    result = call_api(
        "verify", json_output, target=target, version=version, domain=domain
    )
    verification = result.context["verification"]
    release_dir = result.context["release_dir"]
    root = result.context["root"]
    if not verification.has_manifest:
        console.print(f"Release {release_dir.name} has no manifest.")
        return

    rel_name = release_dir.relative_to(root).as_posix() if release_dir.is_relative_to(root) else str(release_dir)
    console.print(f"[bold]Verifying release {rel_name}:[/bold]")
    for inp in verification.inputs:
        if inp.status != "ok":
            console.print(f"  [yellow]input {inp.status} since release:[/yellow] {inp.path}")
    for icon in verification.icons:
        if icon.status != "ok":
            console.print(f"  [yellow]icon {icon.status} in the cache:[/yellow] {icon.path}")
    for art in verification.artifacts:
        color = "green" if art.status in ("identical", "equivalent") else "red"
        symbol = "✓" if art.status in ("identical", "equivalent") else "✗"
        console.print(f"  [{color}]{symbol} {art.name}: {art.status}[/{color}]")
    # Checksums that pass add no line, so valid output stays unchanged.
    for check in verification.checksums:
        if check.status in ("identical", "equivalent"):
            continue
        console.print(f"  [red]✗ {check.name}: {check.status}[/red]")

    if not result.ok:
        raise typer.Exit(code=1)
