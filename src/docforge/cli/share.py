"""Commands that write clean copies of built documents for sending."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape

from docforge.cli.common import call_api, console, fail


def share(
    target: Optional[Path] = typer.Argument(
        None, help="Draft file or folder whose built artifacts are copied"
    ),
    out: Optional[Path] = typer.Option(
        None, "--out", "-o", help="Destination folder (default: <draft dir>/share/)"
    ),
    keep_notes: bool = typer.Option(
        False, "--keep-notes", help="Keep PowerPoint speaker notes in the clean copy"
    ),
    check: Optional[Path] = typer.Option(
        None, "--check", help="Report traces in one DOCX, PPTX or PDF without changing it"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Write clean copies of built documents, or check a file for traces left by its writer."
    result = call_api(
        "share",
        json_output,
        target=target,
        out=out,
        keep_notes=keep_notes,
        check=check,
    )
    if check is not None:
        traces = result.context["traces"]
        if not traces:
            console.print(
                f"[green bold]✓ No traces found[/green bold] in {escape(str(check))}"
            )
            return
        console.print(
            f"[yellow bold]Traces found[/yellow bold] in {escape(str(check))}:"
        )
        for trace in traces:
            console.print(f"  [yellow]•[/yellow] {escape(trace)}")
        raise typer.Exit(code=1)
    if not result.ok:
        for problem in result.problems:
            console.print(f"[red]✗[/red] {escape(problem.message)}")
        fail("Cannot share: the build is missing or stale.")
    console.print(
        f"[green bold]✓ Clean copies written to[/green bold] "
        f"{escape(str(result.context['output_dir']))}"
    )
    for report in result.context["reports"]:
        console.print(f"\n[bold]{escape(report.output.name)}[/bold]")
        if report.removed:
            for item in report.removed:
                console.print(f"  [dim]-[/dim] {escape(item)}")
        else:
            console.print("  [dim]nothing to remove[/dim]")
    console.print()
