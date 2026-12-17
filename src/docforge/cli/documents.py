"""Commands that compile and check a single draft."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape

from docforge.cli.common import call_api, console, print_issues


def build(
    target_path: Path = typer.Argument(
        ..., help="Path to draft markdown file or directory containing draft.md"
    ),
    formats: Optional[str] = typer.Option(
        None, "--formats", "-f", help="Comma-separated formats (docx, pdf, txt, pptx, md, qmd, html, viewer)"
    ),
    template_dir: Optional[Path] = typer.Option(
        None,
        "--templates",
        "-t",
        help="Templates directory (default: <project root>/templates)",
    ),
    diagrams: str = typer.Option(
        "svg", "--diagrams", help="Diagrams in the md export: svg, mermaid or both"
    ),
    no_notes: bool = typer.Option(
        False, "--no-notes", help="Leave speaker notes out of the md, qmd and html exports"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Compile Markdown draft with YAML frontmatter into DOCX, PDF, or PPTX documents."
    result = call_api(
        "build",
        json_output,
        target=target_path,
        formats=formats,
        template_dir=template_dir,
        diagrams=diagrams,
        notes=not no_notes,
    )
    ir = result.context["ir"]
    for problem in result.problems:
        if problem.severity == "warning":
            console.print(
                f"[yellow bold]Warning:[/yellow bold] {escape(problem.message)}"
            )
    console.print(
        f"[bold cyan]Building document:[/bold cyan] {ir.frontmatter.title} ({ir.frontmatter.doc_type})"
    )
    for item in result.context["rendered"]:
        if item.success:
            pages = f" ({item.page_count} pages)" if item.page_count else ""
            console.print(
                f"  [green]✓ Generated {item.format.upper()}:[/green] {item.output_path}{pages}"
            )
        else:
            console.print(
                f"  [red]✗ Failed {item.format.upper()}:[/red] {escape(item.error_message or '')}"
            )
    if not result.ok:
        raise typer.Exit(code=1)


def diagram(
    target_path: str = typer.Argument(
        ...,
        help="Draft markdown file with diagram blocks, one diagram YAML file, 'import' or 'compare'",
    ),
    import_target: Optional[Path] = typer.Argument(
        None, help="File written after 'import': Mermaid (.mmd), D2 (.d2), draw.io (.drawio), PlantUML (.puml), or an SVG, PNG or PDF image"
    ),
    compare_image: Optional[Path] = typer.Argument(
        None, help="With 'compare': the original image the diagram YAML redraws"
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Directory for the SVG files (default: previews/ beside a draft), or the YAML file written by an import",
    ),
    check_only: bool = typer.Option(
        False, "--check", help="Only validate the diagrams; write no files"
    ),
    print_layout: bool = typer.Option(
        False,
        "--print-layout",
        help="Print each diagram with its automatic layout filled in, ready to freeze by hand",
    ),
    suggest: bool = typer.Option(
        False,
        "--suggest",
        help="Print each grid diagram with an 'at' added to every element the tool placed",
    ),
    write: bool = typer.Option(
        False, "--write", help="With --suggest, write the placed 'at' values into the file"
    ),
    fenced: bool = typer.Option(
        False, "--fenced", help="Wrap the imported YAML in a ```diagram fenced block"
    ),
    diagram_type: Optional[str] = typer.Option(
        None,
        "--type",
        help="Diagram type for an import (default: c4-container, or the C4 header)",
    ),
    variant: str = typer.Option(
        "full",
        "--variant",
        help="Deck variant whose slide region the diagram is measured against",
    ),
    report: bool = typer.Option(
        False,
        "--report",
        help="Print a quality report per diagram block (text size, crossings, bends, pills, space); writes nothing",
    ),
    baseline: Optional[Path] = typer.Option(
        None, "--baseline", help="With --report, show each metric's change against a saved --report --json"
    ),
    to: str = typer.Option(
        "svg", "--to", help="Export format: svg, png, pdf, drawio or mermaid"
    ),
    width: Optional[int] = typer.Option(
        None, "--width", help="PNG width in pixels (default 1600, at most 4000)"
    ),
    no_source: bool = typer.Option(
        False, "--no-source", help="Leave the diagram YAML out of exported SVG and PNG files"
    ),
    recognise: bool = typer.Option(
        False, "--recognise", help="With 'import': read a PNG or JPG with no source as a draft (needs the 'vision' extra)"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Render diagram blocks to SVG, PNG, PDF, draw.io or Mermaid, print an automatic layout, or import diagrams."
    result = call_api(
        "diagram",
        json_output,
        draft=target_path,
        check=check_only,
        output=output,
        print_layout=print_layout,
        import_target=import_target,
        fenced=fenced,
        diagram_type=diagram_type,
        variant=variant,
        suggest=suggest or write,
        write=write,
        report=report or baseline is not None,
        baseline=baseline,
        to=to,
        width=width,
        no_source=no_source,
        compare_image=compare_image,
        recognise=recognise,
    )
    if result.context.get("report"):
        from diagramforge.report import format_table

        for problem in result.problems:
            typer.echo(f"line {problem.line}: {problem.code}: {problem.message}", err=True)
        typer.echo(format_table(result.data["diagrams"]), nl=False)
        if not result.ok:
            raise typer.Exit(code=1)
        return
    if result.context.get("suggest"):
        for problem in result.problems:
            typer.echo(f"line {problem.line}: {problem.code}: {problem.message}", err=True)
        if result.data["written"]:
            for artifact in result.artifacts:
                typer.echo(f"Wrote {artifact}", err=True)
        elif write:
            typer.echo("Every element already has an 'at'; nothing to write.", err=True)
        else:
            for item in result.data["suggestions"]:
                typer.echo(item["yaml"], nl=False)
                typer.echo()
        if not result.ok:
            raise typer.Exit(code=1)
        return
    if target_path == "compare":
        for problem in result.problems:
            typer.echo(f"{problem.code}: {problem.message}", err=True)
        if result.data.get("compare"):
            typer.echo(f"Wrote {result.data['compare']}", err=True)
        if not result.ok:
            raise typer.Exit(code=1)
        return
    if target_path == "import":
        for problem in result.problems:
            typer.echo(problem.message, err=True)
        if output is not None:
            typer.echo(f"Wrote {output}", err=True)
        else:
            typer.echo(result.data["yaml"], nl=False)
        return
    path = result.context["path"]
    if not result.context["sources"]:
        console.print(
            f"[yellow]No diagram blocks found in[/yellow] {escape(str(path))}"
        )
        return
    if print_layout:
        for problem in result.problems:
            index = result.context["lines"].index(problem.line) + 1
            typer.echo(
                f"Diagram {index} (line {problem.line}): {problem.code}: {problem.message}",
                err=True,
            )
        for text in result.data["layouts"]:
            typer.echo(text, nl=False)
            typer.echo()
        if not result.ok:
            raise typer.Exit(code=1)
        return
    for problem in result.problems:
        index = result.context["lines"].index(problem.line) + 1
        label = f"Diagram {index} (line {problem.line})"
        color = {"warning": "yellow", "info": "cyan"}.get(problem.severity, "red")
        console.print(
            f"[{color}]{escape(label)}:[/{color}] {escape(problem.code)}: {escape(problem.message)}"
        )
    if check_only:
        if not result.ok:
            raise typer.Exit(code=1)
        if result.problems:
            console.print("[green]No diagram errors.[/green]")
        else:
            console.print("[green]No diagram problems.[/green]")
        return
    for name in result.context["names"]:
        svg_path = result.context["directory"] / name
        if any(Path(artifact).name == name for artifact in result.artifacts):
            console.print(f"[green]✓ Generated diagram:[/green] {svg_path}")
    if not result.ok:
        raise typer.Exit(code=1)


def validate(
    target_path: Path = typer.Argument(..., help="Draft file or directory to validate"),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Validate draft markdown, check unresolved placeholders, verify page limits and PNG snapshots."
    result = call_api("validate", json_output, target=target_path)
    report = result.context["report"]
    draft_file = result.context["draft"]
    console.print(f"\n[bold]Validation Report for:[/bold] {draft_file}")
    if report.page_counts:
        counts = ", ".join(
            f"{k.upper()}: {v} pages" for k, v in report.page_counts.items()
        )
        console.print(f"[cyan]Page Counts:[/cyan] {counts}")
    if report.preview_images:
        console.print(
            f"[magenta]Preview Images Generated ({len(report.preview_images)}):[/magenta]"
        )
        for img in report.preview_images:
            console.print(f"  - {img}")
    if not report.issues:
        console.print(
            "\n[green bold]✓ All validation checks passed! Document is ready for publishing.[/green bold]\n"
        )
        return
    print_issues(report)
    if not report.is_valid:
        console.print("\n[red bold]Validation failed with errors.[/red bold]\n")
        raise typer.Exit(code=1)
    else:
        console.print("\n[yellow bold]Validation passed with warnings.[/yellow bold]\n")


def lint(
    target_path: Path = typer.Argument(
        ..., help="Draft file or directory containing draft.md"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Point out writing habits worth a second look. Only warns, and never blocks publishing."
    result = call_api("lint", json_output, target=target_path)
    report = result.context["report"]
    draft_file = result.context["draft"]
    console.print(f"\n[bold]Style Report for:[/bold] {escape(str(draft_file))}")
    if report.issues:
        print_issues(report)
        console.print(
            "[yellow]These are suggestions. Read the text aloud and keep what sounds like you.[/yellow]\n"
        )
    else:
        console.print("[green]No style warnings.[/green]\n")


def ats_check(
    target_path: Path = typer.Argument(
        ..., help="Draft file or directory containing draft.md and both built formats"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Check PDF and DOCX ATS readability locally, without generating previews."
    result = call_api("ats_check", json_output, target=target_path)
    report = result.context["report"]
    draft_file = result.context["draft"]
    console.print(f"\n[bold]ATS Report for:[/bold] {escape(str(draft_file))}")
    if report.issues:
        print_issues(report)
    if not report.is_valid:
        console.print("[red bold]ATS checks failed.[/red bold]")
        raise typer.Exit(code=1)
    console.print("[green bold]ATS checks passed.[/green bold]")
