"""Commands owned by the presentation pack."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import typer

from docforge.cli.common import console, fail, project_root
from docforge.packs import PackCommand
from docforge.scaffold import ScaffoldError


def deck(
    slug: str = typer.Argument(..., help="Presentation slug, used as workspace/presentation/<slug>/"),
    topic: Optional[str] = typer.Option(None, "--topic", "-t", help="Topic for the presentation"),
    from_files: Optional[List[Path]] = typer.Option(None, "--from", "-f", help="Source material files to extract"),
    lang: str = typer.Option("en", "--lang", "-l", help="Language code (default: en)"),
    slides: Optional[int] = typer.Option(None, "--slides", "-s", help="Desired number of slides"),
    ocr: bool = typer.Option(False, "--ocr", help="Perform OCR on pages without a text layer"),
    ocr_lang: str = typer.Option("spa+eng", "--ocr-lang", help="Languages for OCR (default: spa+eng)"),
    structured: bool = typer.Option(False, "--structured", help="Extract structure (headings, tables) from PDF"),
):
    """Scaffold a presentation draft and material under workspace/presentation/<slug>/."""
    root = project_root()
    from docforge.packs.presentation.authoring import create_deck_scaffold

    try:
        created = create_deck_scaffold(
            root=root,
            slug=slug,
            topic=topic,
            from_files=from_files,
            lang=lang.strip(),
            slides=slides,
            ocr=ocr,
            ocr_lang=ocr_lang,
            structured=structured,
        )
    except (ScaffoldError, ValueError) as error:
        fail(str(error))

    console.print(f"[green bold]Created presentation deck for '{slug}':[/green bold]")
    for path in created:
        console.print(f"  {path.relative_to(root).as_posix()}")
    console.print(
        f"\nEdit draft.md and run [bold]docforge build workspace/presentation/{slug}/[/bold] "
        f"and [bold]docforge validate workspace/presentation/{slug}/[/bold].\n"
    )


def commands() -> List[PackCommand]:
    """``docforge deck`` keeps its place after ``docforge new``."""
    return [PackCommand("deck", deck, after="new")]
