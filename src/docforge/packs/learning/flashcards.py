"""Flashcards, doc type ``flashcards``: a book's terms, pitfalls and decisions to review.

Every card quotes the edition: the front is a glossary term, a pitfall's name or a decision's
question; the back is the term's meaning, the pitfall's remedy or the options with when to choose
each. Each card cites its section, linked to the book's site when ``book_url`` is set.
``<!-- flashcards -->`` becomes one table per chapter for print and Word; the ``viewer`` format
shows the same cards one at a time, to flip (``cards`` mode of DesignForge's viewer).

Frontmatter: ``study`` (the book's ``study.json``), ``chapters`` (default: all), ``cards``
(any of ``terms``, ``pitfalls``, ``decisions``; default all three), ``book``, ``edition`` and
``book_url``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin
from docforge.packs.learning.study import (
    StudyError,
    chapters,
    cite,
    last_sentence,
    load_study,
    missing_chapters,
    section_link,
    term_where,
)

MARKER = "<!-- flashcards -->"
KINDS = ("terms", "pitfalls", "decisions")
KIND_LABELS = {"terms": ("Term", "Término"), "pitfalls": ("Pitfall", "Error común"), "decisions": ("Decision", "Decisión")}


class LearningFields(CoverMetaMixin, BaseModel):
    """Frontmatter the learning pack's types share."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("book", "Libro", "Book", None),
        ("edition", "Edición", "Edition", None),
    )

    model_config = ConfigDict(extra="forbid")

    study: Optional[str] = Field(None, description="The book's study.json, written by `handbookforge study`")
    chapters: List[int] = Field(default_factory=list, description="Chapters to cover (default: all)")
    book: Optional[str] = Field(None, description="Title of the book, for the cover")
    edition: Optional[str] = Field(None, description="Edition the study data comes from, such as 1.1.0")
    book_url: Optional[str] = Field(None, description="Web address of the book's site; sections link to it")

    @field_validator("chapters", mode="before")
    @classmethod
    def _numbers(cls, value: Any) -> List[int]:
        if value in (None, ""):
            return []
        if isinstance(value, (int, str)):
            value = [value]
        return [int(item) for item in value]

    @field_validator("edition", mode="before")
    @classmethod
    def _text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)


class FlashcardsFields(LearningFields):
    cards: List[str] = Field(default_factory=lambda: list(KINDS), description="Kinds of card: terms, pitfalls, decisions")

    @field_validator("cards", mode="before")
    @classmethod
    def _kinds(cls, value: Any) -> List[str]:
        kinds = list(t.items(value)) if value is not None else list(KINDS)
        unknown = [kind for kind in kinds if kind not in KINDS]
        if unknown:
            raise ValueError(f"unknown card kinds {', '.join(unknown)}; use {', '.join(KINDS)}")
        return kinds


def _options_text(decision: Dict[str, Any], language: str) -> str:
    parts = []
    for option in decision.get("options", []):
        when = option.get("choose_when")
        parts.append(f"{option['option']}: {t.pick(language, 'when', 'cuando')} {when}" if when else option["option"])
    return "; ".join(parts)


def build_cards(data: Dict[str, Any], frontmatter: Any) -> List[Dict[str, Any]]:
    """Every card, chapter by chapter and kind by kind, in the order the book gives them."""
    language = t.lang(frontmatter)
    kinds = getattr(frontmatter, "cards", None) or list(KINDS)
    book_url = getattr(frontmatter, "book_url", None)
    out: List[Dict[str, Any]] = []
    for chapter in chapters(data, getattr(frontmatter, "chapters", None)):
        for kind in kinds:
            if kind == "terms":
                entries = [(term["term"], term["meaning"], term_where(chapter, term)) for term in chapter.get("terms", [])]
            elif kind == "pitfalls":
                entries = [
                    (pitfall["name"], last_sentence(pitfall.get("fix") or pitfall["text"]), pitfall.get("where"))
                    for pitfall in chapter.get("pitfalls", [])
                ]
            else:
                entries = [
                    (decision["question"], _options_text(decision, language), decision.get("where"))
                    for decision in chapter.get("decisions", [])
                    if decision.get("question") and decision.get("options")
                ]
            for front, back, where in entries:
                card = {
                    "kind": kind,
                    "chapter": chapter.get("number"),
                    "chapter_title": chapter.get("title", ""),
                    "front": front,
                    "back": back,
                    "section": str((where or {}).get("section") or chapter.get("number")),
                    "cite": cite(chapter, where, book_url),
                }
                link = section_link(chapter, where, book_url)
                if link:
                    card["link"] = link
                out.append(card)
    return out


def render_cards(cards: List[Dict[str, Any]], language: str) -> str:
    if not cards:
        return t.note(language, "No cards: the study file has no entries for these chapters and kinds.",
                      "Sin tarjetas: el archivo de estudio no tiene entradas para estos capítulos y tipos.")
    blocks: List[str] = []
    seen: Dict[Any, List[Dict[str, Any]]] = {}
    for card in cards:
        seen.setdefault(card["chapter"], []).append(card)
    headers = (["Tipo", "Anverso", "Reverso", "Sección"] if t.spanish(language) else ["Kind", "Front", "Back", "Section"])
    for number, group in seen.items():
        title = group[0]["chapter_title"]
        blocks.append(f"## {t.pick(language, 'Chapter', 'Capítulo')} {number}: {title}")
        blocks.append("")
        rows = [
            [t.pick(language, *KIND_LABELS[card["kind"]]), card["front"], card["back"], card["cite"]]
            for card in group
        ]
        table = t.table(headers, rows, t.pick(language, f"Flashcards of chapter {number}", f"Tarjetas del capítulo {number}"),
                        f"tbl-flashcards-{number}")
        blocks.append(table)
        blocks.append("")
    return "\n".join(blocks).rstrip()


def expand_flashcards(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    if getattr(frontmatter, "doc_type", "") != "flashcards" or MARKER not in markdown:
        return markdown
    from docforge.packs import PackError

    try:
        data = load_study(frontmatter, draft_path, root)
    except StudyError as error:
        raise PackError(str(error)) from error
    return markdown.replace(MARKER, render_cards(build_cards(data, frontmatter), t.lang(frontmatter)))


def check_study(ir: Any, root: Optional[Path], say: t.Reporter, rule: str) -> Optional[Dict[str, Any]]:
    """The study data, after reporting a missing file, unknown chapters or another edition."""
    frontmatter = ir.frontmatter
    try:
        data = load_study(frontmatter, ir.source_file, root)
    except StudyError as error:
        say.error(f"{rule}_study", str(error))
        return None
    missing = missing_chapters(data, getattr(frontmatter, "chapters", None))
    if missing:
        say.error(f"{rule}_chapter_unknown", f"Chapters {', '.join(map(str, missing))} are not in the study file")
    edition = getattr(frontmatter, "edition", None)
    studied = (data.get("book") or {}).get("edition")
    if edition and studied and str(edition) != str(studied):
        say.error(f"{rule}_edition", f"edition {edition} but the study file is from edition {studied}")
    url = getattr(frontmatter, "book_url", None)
    if url and not url.startswith("https://"):
        say.error(f"{rule}_book_url", f"book_url '{url}' must be an https address")
    return data


def check_flashcards(ir: Any, root: Optional[Path], report: Any) -> None:
    say = t.Reporter(report)
    data = check_study(ir, root, say, "flashcards")
    if data is None:
        return
    if not build_cards(data, ir.frontmatter):
        say.warning("flashcards_empty", "No cards: the chosen chapters have no terms, pitfalls or decisions")
