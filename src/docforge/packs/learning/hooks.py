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

    The other learning types have no viewer: they are read as web pages (DesignForge DF-DEC-008).
    """
    from docforge.packs.learning.flashcards import build_cards
    from docforge.packs.learning.quiz import build_questions
    from docforge.packs.learning.study import load_study

    fm = SimpleNamespace(**frontmatter)
    data = load_study(fm, Path(draft_path) if draft_path else None, Path(root) if root else None)
    language = t.lang(fm)
    if doc_type not in ("flashcards", "quiz"):
        return None
    items: List[Dict[str, Any]] = []
    if doc_type == "flashcards":
        for card in build_cards(data, fm):
            items.append({"kind": t.pick(language, *KIND_LABELS[card["kind"]]), "front": card["front"],
                          "back": card["back"], **_source(card)})
        return {"mode": "cards", "items": items, **_related(data, fm, language), **_previews(data, fm, language, items)}
    for question in build_questions(data, fm):
        item = {"kind": t.pick(language, *KIND_LABELS[question["kind"]]), "question": question["question"],
                "options": question["options"], "answer": question["answer"], **_source(question)}
        for key in ("context", "explanation"):
            if question.get(key):
                item[key] = question[key]
        items.append(item)
    return {"mode": "quiz", "items": items, **_related(data, fm, language), **_previews(data, fm, language, items)}


def _related(data: Dict[str, Any], fm: Any, language: str) -> Dict[str, Any]:
    """The chapters' numbered sections on the book's site, for the viewer's References panel."""
    from docforge.packs.learning.study import chapters, section_link

    book_url = getattr(fm, "book_url", None)
    if not book_url:
        return {}
    groups = []
    for chapter in chapters(data, getattr(fm, "chapters", None)):
        links = [{"title": f"{s.get('section')} {s.get('title', '')}".strip(), "href": section_link(chapter, s, book_url),
                  "section": str(s.get("section"))}
                 for s in chapter.get("sections", []) if s.get("level") == 2 and s.get("id")]
        if links:
            title = f"{t.pick(language, 'Chapter', 'Capítulo')} {chapter.get('number')}: {chapter.get('title', '')}"
            groups.append({"title": title, "links": links})
    return {"related": groups} if groups else {}


def _previews(data: Dict[str, Any], fm: Any, language: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The viewer's section previews (DesignForge DF-DEC-011): for every section an item cites or the
    References panel lists, its title, where it sits, its opening paragraphs as the study file quotes
    them (``sections[].text``) and its subsections. A study file without section text gives none."""
    from docforge.packs.learning.study import chapters, section_link

    book_url = getattr(fm, "book_url", None)
    if not book_url:
        return {}
    cited = {str(item["cite"]) for item in items if item.get("cite")}
    word = t.pick(language, "Chapter", "Capítulo")
    previews: Dict[str, Dict[str, Any]] = {}
    for chapter in chapters(data, getattr(fm, "chapters", None)):
        sections = {str(s.get("section")): s for s in chapter.get("sections", [])}
        head = f"{word} {chapter.get('number')}: {chapter.get('title', '')}"
        for key, section in sections.items():
            if not section.get("text") or not (key in cited or section.get("level") == 2):
                continue
            parent = sections.get(key.rsplit(".", 1)[0]) if key.count(".") > 1 else None
            entry: Dict[str, Any] = {
                "title": section.get("title", ""),
                "trail": f"{head} › {parent['section']} {parent.get('title', '')}" if parent else head,
                "text": list(section["text"]),
                "subsections": [f"{number} {s.get('title', '')}" for number, s in sections.items()
                                if number.rsplit(".", 1)[0] == key and number != key],
            }
            href = section_link(chapter, section, book_url)
            if href:
                entry["href"] = href
            previews[key] = entry
    if not previews:
        return {}
    book = data.get("book") or {}
    head_book = {key: str(book[key]) for key in ("title", "edition") if book.get(key)}
    return {"sections": previews, **({"book": head_book} if head_book.get("title") else {})}
