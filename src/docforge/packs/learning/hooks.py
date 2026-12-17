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
    """Flashcards as viewer ``cards`` and a quiz as viewer ``quiz`` items (DesignForge DF-DEC-007)."""
    from docforge.packs.learning.flashcards import build_cards
    from docforge.packs.learning.quiz import build_questions
    from docforge.packs.learning.study import load_study

    if doc_type not in ("flashcards", "quiz"):
        return None
    fm = SimpleNamespace(**frontmatter)
    data = load_study(fm, Path(draft_path) if draft_path else None, Path(root) if root else None)
    language = t.lang(fm)
    items: List[Dict[str, Any]] = []
    if doc_type == "flashcards":
        for card in build_cards(data, fm):
            items.append({"kind": t.pick(language, *KIND_LABELS[card["kind"]]), "front": card["front"],
                          "back": card["back"], **_source(card)})
        return {"mode": "cards", "items": items}
    for question in build_questions(data, fm):
        item = {"kind": t.pick(language, *KIND_LABELS[question["kind"]]), "question": question["question"],
                "options": question["options"], "answer": question["answer"], **_source(question)}
        for key in ("context", "explanation"):
            if question.get(key):
                item[key] = question[key]
        items.append(item)
    return {"mode": "quiz", "items": items}
