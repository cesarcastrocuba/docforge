"""Commands that follow a job application after its documents exist."""

from __future__ import annotations

from typing import Optional

import typer
from rich.markup import escape


from docforge.cli.common import call_api, console


def match(
    slug: str = typer.Argument(..., help="Application slug"),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Compare offer requirements with CV wording and supported profile facts, without a score."
    result = call_api("match", json_output, slug=slug)
    requirements = result.context["requirements"]
    if not result.context["has_profile"]:
        console.print(
            "[yellow]Profile not found or unreadable; profile-only evidence could not be checked.[/yellow]"
        )
    for group, label in (
        ("covered", "Covered by CV"),
        ("profile", "Supported by profile, absent from CV"),
        ("absent", "Absent / unsupported"),
    ):
        console.print(f"[bold]{label}[/bold]")
        found = [item for item in requirements if item.group == group]
        if not found:
            console.print("  (none)")
        for item in found:
            suffix = " [NOT CLAIMABLE: Limits]" if item.forbidden else ""
            console.print(escape(f"  - {item.text}{suffix}"))
            console.print(
                escape(f"    Technical terms: {', '.join(item.terms) or '(none)'}")
            )
            for explanation in item.synonyms:
                console.print(escape(f"    Matched synonym: {explanation}"))


def track(
    slug: str = typer.Argument(..., help="Application slug"),
    sent: Optional[str] = typer.Option(
        None, "--sent", help="Published version sent, e.g. v6"
    ),
    to: Optional[str] = typer.Option(None, "--to", help="Company or recipient"),
    status: Optional[str] = typer.Option(
        None, "--status", help="Application state (free text)"
    ),
    date: Optional[str] = typer.Option(
        None, "--date", help="Sent date, YYYY-MM-DD (default: today)"
    ),
    notes: Optional[str] = typer.Option(None, "--notes", help="Optional history note"),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Append an application event, or show its history when no options are supplied."
    result = call_api(
        "track",
        json_output,
        slug=slug,
        sent=sent,
        to=to,
        status=status,
        date=date,
        notes=notes,
    )
    entries = result.data["history"]
    console.print(escape(f"Application history: {slug}"))
    if not entries:
        console.print("No history recorded.")
    for entry in entries:
        console.print(
            escape(
                f"{entry['date']} | {entry['sent']} | {entry['to']} | {entry['status']}"
            )
        )
        if entry.get("notes"):
            console.print(escape(f"  {entry['notes']}"))


def prep(
    slug: str = typer.Argument(..., help="Application slug"),
    force: bool = typer.Option(
        False, "--force", help="Replace existing interview-prep.md"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Create deterministic interview questions and profile citations for CV claims."
    result = call_api("prep", json_output, slug=slug, force=force)
    output = result.context["output"]
    console.print(escape(f"Interview preparation written to {output}"))
