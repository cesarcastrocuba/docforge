"""Commands that check the environment and turn source files into Markdown."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape
from rich.table import Table

from docforge.ingest.engine import ingest_domain
from docforge.ingest.extractors import ExtractorRegistry, extract_to_markdown
from docforge.ingest.profile import detect_profile_drift

from docforge.cli.common import (
    call_api,
    console,
    fail,
    print_profile_drift,
    project_root,
)


def doctor(
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Diagnose the system environment, installed binaries, and Python packages."
    result = call_api("doctor", json_output)
    console.print("\n[bold blue]=== DocForge Environment Diagnostic ===[/bold blue]\n")
    diag = result.context["diagnostic"]

    # Requirements: the pipeline cannot produce correct documents without these
    req_table = Table(title="Requirements")
    req_table.add_column("Component", style="cyan")
    req_table.add_column("Status", style="bold")
    req_table.add_column("Detail", style="dim")

    for pkg, info in diag["python_packages"].items():
        status = "[green]OK[/green]" if info["installed"] else "[red]Missing[/red]"
        req_table.add_row(f"Python: {pkg}", status, escape(info["error"] or ""))
    for family, installed in diag["fonts"].items():
        status = "[green]OK[/green]" if installed else "[red]Missing[/red]"
        req_table.add_row(f"Font: {family}", status, "PDF templates")
    console.print(req_table)

    # Optional tools: each one only enables an extra check or a faster path
    bin_table = Table(title="Optional Tools")
    bin_table.add_column("Tool", style="cyan")
    bin_table.add_column("Status", style="bold")
    bin_table.add_column("Path", style="dim")
    bin_table.add_column("Used for")

    for name, info in diag["system_binaries"].items():
        status = (
            "[green]OK[/green]" if info["installed"] else "[yellow]Missing[/yellow]"
        )
        bin_table.add_row(name, status, str(info["path"] or "-"), info["description"])
    console.print(bin_table)

    format_table = Table(title="Formats")
    format_table.add_column("Format", style="cyan")
    format_table.add_column("Direction")
    format_table.add_column("Status", style="bold")
    format_table.add_column("Needs", style="dim")
    format_table.add_column("Used for")
    for entry in diag.get("formats", []):
        status = "[green]OK[/green]" if entry["ready"] else "[yellow]Missing " + escape(", ".join(entry["missing"])) + "[/yellow]"
        format_table.add_row(
            entry["format"], entry["direction"], status,
            escape(", ".join(n.removeprefix("py:") for n in entry["needs"]) or "-"), entry["description"],
        )
    console.print(format_table)

    plugin_table = Table(title="Plugins")
    plugin_table.add_column("Kind", style="cyan")
    plugin_table.add_column("Name", style="bold")
    plugin_table.add_column("Provides")
    plugin_table.add_column("Entry point", style="dim")
    for kind, entries in diag.get("plugins", {}).items():
        for entry in entries:
            provides = entry.get("format") or ", ".join(entry.get("extensions", []))
            plugin_table.add_row(
                kind, entry.get("name", ""), provides, entry.get("entry_point", "")
            )
    if any(diag.get("plugins", {}).values()):
        console.print(plugin_table)
    else:
        console.print("[dim]No external plugins loaded.[/dim]")
    for warning in diag.get("plugin_warnings", []):
        console.print(f"[yellow bold]Warning:[/yellow bold] {escape(warning)}")

    console.print(f"\n[bold]Python Runtime:[/bold] {diag['python_version']}")
    if diag["status"] == "ok":
        console.print(
            "[green bold]Environment is fully operational for PDF and DOCX pipelines![/green bold]\n"
        )
    elif diag["status"] == "warning":
        console.print(
            "[yellow bold]Requirements are met, but some optional tools are missing.[/yellow bold]\n"
        )
    else:
        console.print(
            "[red bold]Some requirements are missing. See the Requirements table.[/red bold]\n"
        )


def ingest(
    domain: str = typer.Option("curriculum", "--domain", "-d", help="Domain under resources/ (e.g. curriculum)"),
    base_dir: Optional[Path] = typer.Option(None, "--dir", help="Project root directory (default: discovered root)"),
    force: bool = typer.Option(False, "--force", help="Re-extract every source even if its hash is unchanged"),
    ocr: bool = typer.Option(False, "--ocr", help="Perform OCR on pages without a text layer"),
    ocr_lang: str = typer.Option("spa+eng", "--ocr-lang", help="Languages for OCR (default: spa+eng)"),
    structured: bool = typer.Option(False, "--structured", help="Extract structure (headings, tables) from PDF"),
):
    """Deterministically ingest raw documents (PDF, DOCX, PPTX, TXT) into normalized Markdown."""
    root = base_dir if base_dir is not None else project_root()
    console.print(f"[bold cyan]Ingesting raw documents for domain:[/bold cyan] {domain}")
    registry = ExtractorRegistry()
    for warning in registry.warnings:
        console.print(f"[yellow bold]Warning:[/yellow bold] {escape(warning)}")
    try:
        manifest = ingest_domain(
            domain=domain,
            base_dir=root,
            force=force,
            registry=registry,
            ocr=ocr,
            ocr_lang=ocr_lang,
            structured=structured,
        )
    except (OSError, ValueError, RuntimeError) as error:
        fail(str(error))

    table = Table(title=f"Ingestion Manifest: {domain}")
    table.add_column("File", style="cyan")
    table.add_column("Format", style="magenta")
    table.add_column("Normalized Markdown", style="green")
    table.add_column("Extracted Chars", justify="right")

    for s in manifest.sources:
        table.add_row(s.relative_path, s.source_format, s.normalized_md_path, str(s.extracted_chars))

    console.print(table)
    console.print(f"[green]Ingestion complete. {len(manifest.sources)} files tracked in manifest.[/green]\n")
    print_profile_drift(detect_profile_drift(domain=domain, base_dir=root, manifest=manifest))


def convert(
    source: Path = typer.Argument(..., help="File to convert (PDF, DOCX, DOC, PPTX, TXT, MD)"),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output Markdown path (default: <name>.md beside the source)"
    ),
    force: bool = typer.Option(False, "--force", help="Overwrite the output if it already exists"),
    ocr: bool = typer.Option(False, "--ocr", help="Perform OCR on pages without a text layer"),
    ocr_lang: str = typer.Option("spa+eng", "--ocr-lang", help="Languages for OCR (default: spa+eng)"),
    structured: bool = typer.Option(False, "--structured", help="Extract structure (headings, tables) from PDF"),
):
    """Convert a document to Markdown without needing a DocForge project."""
    if not source.is_file():
        fail(f"File not found: {source}")

    registry = ExtractorRegistry()
    for warning in registry.warnings:
        console.print(f"[yellow bold]Warning:[/yellow bold] {escape(warning)}")
    try:
        markdown = extract_to_markdown(
            source,
            registry=registry,
            ocr=ocr,
            ocr_lang=ocr_lang,
            structured=structured,
        )
    except (OSError, ValueError, RuntimeError) as error:
        fail(str(error))

    destination = output if output is not None else source.with_suffix(".md")
    if destination.exists() and not force:
        fail(f"Refusing to overwrite {destination}; use --force to replace it")
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(markdown, encoding="utf-8")
    except OSError as error:
        fail(f"Cannot write {destination}: {error}")

    console.print(f"[green bold]✓ Converted {source} to {destination}[/green bold]")
