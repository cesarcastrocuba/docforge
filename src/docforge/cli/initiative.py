"""``docforge initiative``: version a set of documents that travel together."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Optional

import typer
from rich.markup import escape
from rich.table import Table

from docforge.cli.common import console, project_root

if TYPE_CHECKING:
    from docforge.api import Problem
    from docforge.initiative.models import Issue

initiative_app = typer.Typer(
    help="Version and publish a set of documents together: deck, blueprint, ADRs."
)

_LEVEL_STYLE = {"error": "red", "warning": "yellow", "info": "cyan"}


def _relative(path: Optional[Path], root: Path) -> Optional[str]:
    if path is None:
        return None
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except (OSError, ValueError):
        return Path(path).as_posix()


def _problem(issue: Issue) -> Problem:
    from docforge.api import Problem

    return Problem(
        code=issue.code,
        severity=issue.severity,  # type: ignore[arg-type]  # error, warning or info
        message=issue.message,
        file=issue.file,
        line=issue.line,
    )


def _emit(
    command: str,
    json_output: bool,
    *,
    data: dict,
    issues: list[Issue],
    artifacts: list[str] | None = None,
) -> None:
    from docforge.api import Result

    result = Result(
        command=command,
        ok=not any(issue.severity == "error" for issue in issues),
        data=data,
        problems=[_problem(issue) for issue in issues],
        artifacts=artifacts or [],
    )
    if json_output:
        typer.echo(json.dumps(result.model_dump(mode="json"), ensure_ascii=False))
        raise typer.Exit(code=0 if result.ok else 1)
    _print_issues(issues)
    if not result.ok:
        raise typer.Exit(code=1)


def _print_issues(issues: list[Issue]) -> None:
    if not issues:
        return
    table = Table(title="Initiative Issues")
    table.add_column("Level", style="bold")
    table.add_column("Code", style="cyan")
    table.add_column("Message")
    for issue in issues:
        style = _LEVEL_STYLE.get(issue.severity, "white")
        table.add_row(
            f"[{style}]{issue.severity.upper()}[/{style}]",
            escape(issue.code),
            escape(issue.message),
        )
    console.print(table)


def _failure(error: Exception) -> list[Issue]:
    from docforge.initiative import InitiativeError, Issue

    if isinstance(error, InitiativeError):
        return [Issue(code=error.code, severity="error", message=error.message)]
    return [
        Issue(
            code="initiative_failed",
            severity="error",
            message=str(error) or type(error).__name__,
        )
    ]


@initiative_app.command("new")
def new(
    slug: str = typer.Argument(..., help="Initiative slug under workspace/initiative/"),
    title: str = typer.Option(..., "--title", help="Package title"),
    owner: str = typer.Option("Owner", "--owner", help="Owner of the initiative"),
    status: str = typer.Option(
        "draft", "--status", help="draft, review or approved"
    ),
    language: str = typer.Option("en", "--lang", help="en or es"),
    day: Optional[str] = typer.Option(
        None, "--date", help="Package date (YYYY-MM-DD); defaults to today"
    ),
    from_members: Optional[list[str]] = typer.Option(
        None, "--from", help="Existing draft folder to add as a member (repeatable)"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Scaffold an initiative folder, manifest and empty assumptions register."
    root = project_root()
    moment = day or date.today().isoformat()
    from docforge.initiative import create_initiative

    try:
        initiative = create_initiative(
            root,
            slug,
            title=title,
            owner=owner,
            date=moment,
            language=language,
            status=status,
            member_paths=from_members or [],
        )
    except Exception as error:
        _emit("initiative new", json_output, data={}, issues=_failure(error))
        return
    artifacts = [
        _relative(path, root)
        for path in (
            initiative.manifest_path,
            initiative.assumptions_path,
            initiative.changelog_path,
        )
        if path is not None and path.is_file()
    ]
    _emit(
        "initiative new",
        json_output,
        data={
            "slug": slug,
            "directory": _relative(initiative.directory, root),
            "version": initiative.version,
            "members": [member.path for member in initiative.members],
        },
        issues=initiative.issues,
        artifacts=[path for path in artifacts if path is not None],
    )
    if not json_output:
        console.print(
            f"[green bold]✓ Created initiative '{slug}'[/green bold] "
            f"at {_relative(initiative.directory, root)}"
        )
        console.print(f"  manifest: {_relative(initiative.manifest_path, root)}")
        console.print(f"  assumptions: {_relative(initiative.assumptions_path, root)}")


@initiative_app.command("status")
def status(
    slug: str = typer.Argument(..., help="Initiative slug"),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Show members, their builds and validations, and assumptions by status."
    root = project_root()
    from docforge.initiative import status_initiative

    try:
        report = status_initiative(root, slug)
    except Exception as error:
        _emit("initiative status", json_output, data={}, issues=_failure(error))
        return
    initiative = report.initiative
    data = {
        "slug": slug,
        "title": initiative.title,
        "version": initiative.version,
        "status": initiative.status,
        "owner": initiative.owner,
        "date": initiative.date,
        "members": [
            {
                "path": item.member.path,
                "role": item.member.role,
                "type": item.member.doc_type,
                "title": item.member.title,
                "version": item.member.version,
                "status": item.member.status,
                "build": item.build,
                "validate": item.validate,
                "errors": item.errors,
                "warnings": item.warnings,
            }
            for item in report.members
        ],
        "assumptions": report.assumptions,
        "changelog": _relative(initiative.changelog_path, root),
    }
    _emit("initiative status", json_output, data=data, issues=report.issues)
    if json_output:
        return
    console.print(
        f"[bold]{escape(initiative.title)}[/bold] "
        f"v{initiative.version} ({initiative.status}) — "
        f"{escape(initiative.owner)}, {initiative.date}"
    )
    table = Table(title="Initiative Members")
    table.add_column("Type", style="cyan")
    table.add_column("Title", style="bold")
    table.add_column("Role")
    table.add_column("Version / status")
    table.add_column("Build")
    table.add_column("Validate")
    for item in report.members:
        member = item.member
        build_color = {
            "fresh": "green",
            "stale": "yellow",
            "missing": "red",
            "unknown": "white",
        }.get(item.build, "white")
        validate_color = {
            "ok": "green",
            "warning": "yellow",
            "error": "red",
            "unknown": "white",
        }.get(item.validate, "white")
        validate_text = item.validate
        if item.errors or item.warnings:
            validate_text += f" ({item.errors}e/{item.warnings}w)"
        table.add_row(
            member.doc_type or "?",
            escape(member.title or member.path),
            escape(member.role or ""),
            escape(member.version or member.status or "—"),
            f"[{build_color}]{item.build}[/{build_color}]",
            f"[{validate_color}]{validate_text}[/{validate_color}]",
        )
    console.print(table)
    assumed = ", ".join(
        f"{name} {count}" for name, count in report.assumptions.items()
    )
    console.print(f"[bold]Assumptions:[/bold] {assumed}")


def _run_members(
    command: str, slug: str, json_output: bool, *, keep_going: bool
) -> None:
    from docforge.initiative import build_initiative, validate_initiative

    root = project_root()
    runner = build_initiative if command == "initiative build" else validate_initiative
    try:
        report = runner(root, slug, keep_going=keep_going)
    except Exception as error:
        _emit(command, json_output, data={}, issues=_failure(error))
        return
    artifacts: list[str] = []
    if command == "initiative build":
        for entry in report.results:
            if not entry.get("ok"):
                continue
            member = next(
                (m for m in report.initiative.members if m.path == entry["path"]), None
            )
            if member is None or member.draft is None:
                continue
            for fmt in entry.get("formats", []):
                artifact = member.draft.parent / f"{member.draft.stem}.{fmt}"
                relative = _relative(artifact, root)
                if artifact.is_file() and relative:
                    artifacts.append(relative)
    data = {
        "slug": slug,
        "version": report.initiative.version,
        "members": report.results,
    }
    if command == "initiative validate":
        data["checks"] = ["manifest", "assumptions", "members", "consistency"]
    _emit(command, json_output, data=data, issues=report.issues, artifacts=artifacts)
    if json_output:
        return
    for entry in report.results:
        status_text = "✓" if entry.get("ok") else "✗"
        color = "green" if entry.get("ok") else "red"
        suffix = " (skipped)" if entry.get("skipped") else ""
        console.print(f"[{color}]{status_text}[/{color}] {escape(entry['path'])}{suffix}")
    if report.ok:
        console.print(
            f"[green bold]✓ {command.replace('initiative ', '').title()} "
            f"finished for '{slug}'.[/green bold]"
        )


@initiative_app.command("build")
def build(
    slug: str = typer.Argument(..., help="Initiative slug"),
    keep_going: bool = typer.Option(
        False, "--keep-going", help="Continue with the remaining members after a failure"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Build every member in package order."
    _run_members("initiative build", slug, json_output, keep_going=keep_going)


@initiative_app.command("validate")
def validate(
    slug: str = typer.Argument(..., help="Initiative slug"),
    keep_going: bool = typer.Option(
        False, "--keep-going", help="Continue with the remaining members after a failure"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Validate the manifest, assumptions, every member and their consistency."
    _run_members("initiative validate", slug, json_output, keep_going=keep_going)


@initiative_app.command("bump")
def bump(
    slug: str = typer.Argument(..., help="Initiative slug"),
    major: bool = typer.Option(False, "--major", help="Raise the major version"),
    minor: bool = typer.Option(False, "--minor", help="Raise the minor version"),
    patch: bool = typer.Option(False, "--patch", help="Raise the patch version"),
    message: str = typer.Option(..., "-m", "--message", help="Changelog notes"),
    day: Optional[str] = typer.Option(
        None, "--date", help="Changelog date (YYYY-MM-DD); defaults to today"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Raise the package version, write it to members and append a changelog entry."
    root = project_root()
    chosen = [
        name for name, selected in (("major", major), ("minor", minor), ("patch", patch)) if selected
    ]
    if len(chosen) != 1:
        from docforge.initiative import Issue

        issue = Issue(
            code="initiative_bump_option",
            severity="error",
            message="Choose exactly one of --major, --minor or --patch.",
        )
        _emit("initiative bump", json_output, data={}, issues=[issue])
        return
    moment = day or date.today().isoformat()
    from docforge.initiative import bump_initiative

    try:
        result = bump_initiative(
            root, slug, part=chosen[0], message=message, date=moment
        )
    except Exception as error:
        _emit("initiative bump", json_output, data={}, issues=_failure(error))
        return
    artifacts = []
    for name in (result["changelog"], "workspace/initiative/" + slug + "/initiative.yaml",
                 "workspace/initiative/" + slug + "/" + ".initiative-state.json"):
        candidate = root / name
        if candidate.is_file():
            artifacts.append(_relative(candidate, root))
    _emit(
        "initiative bump",
        json_output,
        data=result,
        issues=[],
        artifacts=[path for path in artifacts if path is not None],
    )
    if json_output:
        return
    console.print(
        f"[green bold]✓ {slug}: {result['from']} → {result['to']}[/green bold]"
    )
    console.print(f"  changelog: {result['changelog']}")
    console.print(
        "  changed members: " + (", ".join(result["members"]) or "none")
    )
    console.print(
        "  changed assumptions: " + (", ".join(result["assumptions"]) or "none")
    )


@initiative_app.command("publish")
def publish(
    slug: str = typer.Argument(..., help="Initiative slug"),
    share: bool = typer.Option(
        False, "--share", help="Also write the clean delivery copies"
    ),
    json_output: bool = typer.Option(
        False, "--json", help="Emit one structured JSON result"
    ),
):
    "Build, validate and publish every member, then write the combined package."
    root = project_root()
    from docforge.initiative import publish_initiative

    try:
        report = publish_initiative(root, slug, share=share)
    except Exception as error:
        _emit("initiative publish", json_output, data={}, issues=_failure(error))
        return
    data = {
        "slug": slug,
        "version": report.initiative.version,
        "release": report.release,
        "directory": _relative(report.directory, root),
        "members": [
            {
                "path": member["path"],
                "release": member["release"],
                "pdf": member["pdf"],
            }
            for member in report.members
        ],
        "share": share,
    }
    _emit(
        "initiative publish",
        json_output,
        data=data,
        issues=report.issues,
        artifacts=report.files,
    )
    if json_output:
        return
    console.print(
        f"[green bold]✓ Published initiative '{slug}' {report.release}:[/green bold] "
        f"{_relative(report.directory, root)}"
    )
    for member in report.members:
        console.print(f"  {member['release']}")
    if share:
        console.print(f"  clean copies: {_relative(report.directory, root)}/share")
