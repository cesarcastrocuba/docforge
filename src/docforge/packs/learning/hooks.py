"""Hooks of the learning pack (docs/packs/pack-api.md)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

from docforge.packs.architecture import tabular as t
from docforge.packs.learning.flashcards import KIND_LABELS


def _source(entry: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"cite": entry["section"]}
    if entry.get("link"):
        out["link"] = entry["link"]
    return out


def viewer_items(doc_type: str, frontmatter: Dict[str, Any], draft_path: Optional[str], root: Optional[str]) -> Optional[Dict[str, Any]]:
    """Flashcards as viewer ``cards`` and a quiz as viewer ``quiz`` items (DesignForge DF-DEC-007).

    The other learning types give no items (the viewer shows their PDF pages), only ``related``.
    """
    from docforge.packs.learning.flashcards import build_cards
    from docforge.packs.learning.quiz import build_questions
    from docforge.packs.learning.study import load_study

    fm = SimpleNamespace(**frontmatter)
    data = load_study(fm, Path(draft_path) if draft_path else None, Path(root) if root else None)
    language = t.lang(fm)
    if doc_type not in ("flashcards", "quiz"):
        # Reports and the infographic are shown page by page; they still get the References panel.
        return {"mode": "pages", "items": [], **_related(data, fm, language)}
    items: List[Dict[str, Any]] = []
    if doc_type == "flashcards":
        for card in build_cards(data, fm):
            items.append({"kind": t.pick(language, *KIND_LABELS[card["kind"]]), "front": card["front"],
                          "back": card["back"], **_source(card)})
        return {"mode": "cards", "items": items, **_related(data, fm, language)}
    for question in build_questions(data, fm):
        item = {"kind": t.pick(language, *KIND_LABELS[question["kind"]]), "question": question["question"],
                "options": question["options"], "answer": question["answer"], **_source(question)}
        for key in ("context", "explanation"):
            if question.get(key):
                item[key] = question[key]
        items.append(item)
    return {"mode": "quiz", "items": items, **_related(data, fm, language)}


def _related(data: Dict[str, Any], fm: Any, language: str) -> Dict[str, Any]:
    """The chapters' numbered sections on the book's site, for the viewer's References panel."""
    from docforge.packs.learning.study import chapters, section_link

    book_url = getattr(fm, "book_url", None)
    if not book_url:
        return {}
    groups = []
    for chapter in chapters(data, getattr(fm, "chapters", None)):
        links = [{"title": f"{s.get('section')} {s.get('title', '')}".strip(), "href": section_link(chapter, s, book_url)}
                 for s in chapter.get("sections", []) if s.get("level") == 2 and s.get("id")]
        if links:
            title = f"{t.pick(language, 'Chapter', 'Capítulo')} {chapter.get('number')}: {chapter.get('title', '')}"
            groups.append({"title": title, "links": links})
    return {"related": groups} if groups else {}
