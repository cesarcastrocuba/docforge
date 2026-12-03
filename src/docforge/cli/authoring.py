"""Commands that create drafts and calibrate the writing voice."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import typer

from docforge.scaffold import ScaffoldError, create_application
from docforge.validate.voice import VoiceError, write_voice

from docforge.cli.common import (
    console,
    fail,
    project_root,
)


def new(
    slug: str = typer.Argument(..., help="Document slug, used as workspace/<doc_type>/<slug>/"),
    company: Optional[str] = typer.Option(None, "--company", "-c", help="Target company"),
    role: Optional[str] = typer.Option(None, "--role", "-r", help="Target role"),
    lang: str = typer.Option("en", "--lang", "-l", help="Document language (en, es, ...); default: en"),
    doc_type: Optional[str] = typer.Option(
        None, "--type", "-t", help="Document type from a pack (proposal, adr, sad, generic, ...)"
    ),
    kind: Optional[str] = typer.Option(
        None, "--kind", help="Variant of the type, e.g. contract for --type arch-contract"
    ),
):
    """Create a draft from a pack scaffold; without --type, the CV and cover letter for one offer.

    With --type, writes the scaffold of that document type (for example
    `docforge new payments --type sad`). Without it, needs --company and --role
    and creates both job-application drafts from resources/contact.yaml.
    """
    root = project_root()
    if not lang.strip():
        fail("Language cannot be empty. Use 'es', 'en' or another language code.")

    if doc_type:
        from docforge.scaffold import create_document_scaffold

        try:
            created = create_document_scaffold(
                root,
                slug=slug,
                doc_type=doc_type.strip(),
                company=company,
                role=role,
                language=lang.strip(),
                kind=kind.strip() if kind else None,
            )
        except ScaffoldError as error:
            fail(str(error))

        console.print(f"[green bold]Created draft for '{slug}' ({doc_type}):[/green bold]")
        for path in created:
            console.print(f"  {path.relative_to(root).as_posix()}")
        draft_dir = created[0].parent.relative_to(root).as_posix() if created else f"workspace/{doc_type}/{slug}"
        console.print(f"\nFill in the sections, then run [bold]docforge build {draft_dir}/[/bold].\n")
        return

    if not company or not role:
        fail("Missing required option: --company / -c and --role / -r are required for job application drafts.")

    try:
        created = create_application(root, slug=slug, company=company, role=role, language=lang.strip())
    except ScaffoldError as error:
        fail(str(error))

    console.print(f"[green bold]Created drafts for '{slug}':[/green bold]")
    for path in created:
        console.print(f"  {path.relative_to(root).as_posix()}")
    console.print(
        "\nFill in the [TODO] markers, then run "
        f"[bold]docforge release {slug}[/bold] to build, validate and publish both documents.\n"
    )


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
    from docforge.deck import create_deck_scaffold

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


def voice(
    sources: List[Path] = typer.Argument(..., help="Texts you wrote without AI (PDF, DOCX, TXT, MD)"),
    lang: str = typer.Option("en", "--lang", "-l", help="Language of these texts (en, es); default: en"),
):
    """Measure your own writing into resources/voice.md, which calibrates 'lint'."""
    root = project_root()
    try:
        path, metrics = write_voice(root, lang, sources)
    except VoiceError as error:
        fail(str(error))
    console.print(
        f"[green bold]✓ Wrote {path.relative_to(root).as_posix()}[/green bold] "
        f"({metrics['words']} words, {metrics['sentence_mean']} words per sentence)\n"
    )


def import_document(
    source: Path = typer.Argument(..., help="Markdown, Quarto, Word, HTML or PowerPoint file"),
    doc_type: str = typer.Option(..., "--type", help="Document type of the draft, such as adr, sad or deck"),
    to: Optional[Path] = typer.Option(None, "--to", help="Folder for the draft (default: workspace/<type>/<slug>/)"),
    slug: Optional[str] = typer.Option(None, "--slug", help="Slug of the draft folder (default: the file name)"),
    language: Optional[str] = typer.Option(None, "--lang", help="Language of the draft (default: the source's, else en)"),
    json_output: bool = typer.Option(False, "--json", help="Emit one structured JSON result"),
):
    "Turn an existing document into a DocForge draft, adding the type's missing sections as placeholders."
    from rich.markup import escape

    from docforge.cli.common import call_api, console

    result = call_api(
        "import_document", json_output, source=source, doc_type=doc_type, to=to, slug=slug, language=language
    )
    for problem in result.problems:
        console.print(f"[cyan]{problem.code}[/cyan] {escape(problem.message)}")
    console.print(f"[green]Wrote[/green] {escape(result.data['draft'])}")
