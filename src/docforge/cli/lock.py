"""``docforge lock``: check and pin the DocForge a repository builds with."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.markup import escape

from docforge.cli.common import console

lock_app = typer.Typer(help="Check and pin docforge.lock: the exact DocForge a repository builds with.")


@lock_app.command("check")
def lock_check(repo: Path = typer.Argument(Path("."), help="Repository with a docforge.lock")):
    "Fail unless the lock pins an exact version and commit, and that version is installed."
    from docforge.lock import lock_problems

    problems = lock_problems(repo)
    for problem in problems:
        console.print(f"[red]{escape(problem)}[/red]")
    if problems:
        raise typer.Exit(code=1)
    console.print("[green]docforge.lock pins the installed DocForge.[/green]")


@lock_app.command("pin")
def lock_pin(
    repo: Path = typer.Argument(Path("."), help="Repository with a docforge.lock"),
    tag: str = typer.Option(..., "--tag", help="DocForge release tag, e.g. v0.1.0"),
    sha: Optional[str] = typer.Option(None, "--sha", help="The tag's commit, when the network is unavailable"),
):
    "Pin the lock to a DocForge tag: its version and the full SHA of its commit."
    from docforge.lock import LockError, pin_lock

    try:
        path = pin_lock(repo, tag, sha=sha)
    except LockError as error:
        console.print(f"[red]{escape(str(error))}[/red]")
        raise typer.Exit(code=1) from None
    console.print(f"[green]Pinned {escape(str(path))} to {escape(tag)}.[/green]")
