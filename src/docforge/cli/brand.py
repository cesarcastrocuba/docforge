"""Project brand initialization, validation and review artifacts."""

import shutil
from pathlib import Path
from typing import Optional

import typer

from docforge.cli.common import console, fail, project_root
from docforge.design import DIRECTORY, TokenError, load_tokens, resolve_tokens
from docforge.design.preview import create_preview

brand_app = typer.Typer(help="Validate, initialize and preview design tokens.")


def selected(path: Optional[Path]):
    from docforge.project import find_project_root

    return (
        load_tokens(path)
        if path is not None
        else resolve_tokens(root=find_project_root())
    )


@brand_app.command("check")
def check(
    path: Optional[Path] = typer.Argument(
        None, help="Partial or complete token JSON; defaults to the project brand"
    ),
):
    """Check token structure, role references and WCAG contrast rules."""
    try:
        selected(path)
    except (TokenError, OSError, ValueError) as error:
        fail(str(error))
    console.print("[green]Brand tokens are valid (schema, roles and contrast).[/green]")


@brand_app.command("preview")
def preview(
    path: Optional[Path] = typer.Argument(None),
    out: Path = typer.Option(
        ..., "--out", help="Directory for swatches and Office samples"
    ),
):
    """Write HTML, PDF, DOCX, PPTX and both diagram theme samples."""
    try:
        files = create_preview(selected(path), out)
    except (OSError, ValueError) as error:
        fail(str(error))
    for file in files:
        console.print(f"Generated {file}")


@brand_app.command("init")
def init():
    """Copy the default tokens to resources/brand/tokens.json for editing."""
    target = project_root() / "resources/brand/tokens.json"
    if target.exists():
        fail(f"Refusing to overwrite {target}; edit the existing brand file.")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DIRECTORY / "tokens.json", target)
    console.print(f"Created {target}")
