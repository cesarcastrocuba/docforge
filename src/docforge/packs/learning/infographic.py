"""The learning pack's infographic: a chapter at a glance, drawn with DiagramForge's
``infographic`` pack (DG-DEC-006) from a book's study data, with no AI.

``<!-- infographic -->`` expands, per chapter, into ``diagram`` blocks:

- ``steps``: the chapter's numbered sections in reading order, each linked to its section.
- ``cycle``: the chapter's Key Takeaway split at its semicolons, when it has three to eight
  clauses, each clause in the book's words.
- ``compare``: the first ``decisions`` Decision & Trade-off callouts, one option per column with
  when to choose it and what follows.

Pyramids, timelines and key figures need facts the study data does not hold as structure (levels,
dates, figures); the author adds those as ``diagram`` blocks by hand, quoting the book.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

import yaml
from pydantic import Field

from docforge.packs.architecture import tabular as t
from docforge.packs.learning.flashcards import LearningFields
from docforge.packs.learning.study import chapters, section_link

MAX_STEPS = 8
CYCLE_RANGE = (3, 8)
COMPARE_RANGE = (2, 4)


class InfographicFields(LearningFields):
    decisions: int = Field(1, ge=0, le=6, description="Decision & Trade-off callouts drawn per chapter")


def _diagram(payload: Dict[str, Any]) -> str:
    body = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True, default_flow_style=False, width=1000).rstrip()
    return f"```diagram\n{body}\n```"


def takeaway_clauses(text: str) -> List[str]:
    """The Key Takeaway split at its semicolons, each clause as the book writes it."""
    clauses = []
    for part in (text or "").split(";"):
        clause = re.sub(r"^(and|or|y|e|o)\s+", "", part.strip(), flags=re.IGNORECASE).rstrip(". ")
        if clause:
            clauses.append(clause[0].upper() + clause[1:])
    return clauses


def steps(chapter: Dict[str, Any], book_url: Optional[str], language: str) -> Optional[Dict[str, Any]]:
    sections = [s for s in chapter.get("sections", []) if s.get("level") == 2 and s.get("id")][:MAX_STEPS]
    if len(sections) < 2:
        return None
    items = []
    for section in sections:
        item: Dict[str, Any] = {"label": section.get("title", ""), "text": str(section.get("section", ""))}
        link = section_link(chapter, section, book_url)
        if link:
            item["link"] = link
        items.append({k: v for k, v in item.items() if v})
    number = chapter.get("number")
    return {
        "id": f"fig-steps-{number}",
        "type": "steps",
        "title": t.pick(language, f"Chapter {number} in {len(items)} steps", f"El capítulo {number} en {len(items)} pasos"),
        "alt": t.pick(language, f"The numbered sections of chapter {number} in reading order.",
                      f"Las secciones numeradas del capítulo {number} en orden de lectura."),
        "items": items,
    }


def cycle(chapter: Dict[str, Any], book_url: Optional[str], language: str) -> Optional[Dict[str, Any]]:
    clauses = takeaway_clauses(chapter.get("key_takeaway", ""))
    if not CYCLE_RANGE[0] <= len(clauses) <= CYCLE_RANGE[1]:
        return None
    number = chapter.get("number")
    link = section_link(chapter, None, book_url)
    items = [{"label": clause, **({"link": link} if link else {})} for clause in clauses]
    return {
        "id": f"fig-cycle-{number}",
        "type": "cycle",
        "title": t.pick(language, "Key takeaway", "Idea clave"),
        "alt": t.pick(language, f"The key takeaway of chapter {number}, clause by clause, each leading to the next.",
                      f"La idea clave del capítulo {number}, frase a frase, cada una llevando a la siguiente."),
        "items": items,
    }


def compare(chapter: Dict[str, Any], decision: Dict[str, Any], index: int, book_url: Optional[str],
            language: str) -> Optional[Dict[str, Any]]:
    options = decision.get("options", [])
    if not COMPARE_RANGE[0] <= len(options) <= COMPARE_RANGE[1]:
        return None
    link = section_link(chapter, decision.get("where"), book_url)
    when = t.pick(language, "Choose when", "Elige cuando")
    items = []
    for option in options:
        item: Dict[str, Any] = {"label": option.get("option", "")}
        if option.get("choose_when"):
            item["text"] = f"{when}: {option['choose_when']}"
        if option.get("consequences"):
            item["note"] = option["consequences"]
        if link:
            item["link"] = link
        items.append(item)
    number = chapter.get("number")
    return {
        "id": f"fig-compare-{number}-{index}",
        "type": "compare",
        "title": decision.get("question", ""),
        "alt": t.pick(language, f"The options of a decision in chapter {number}, side by side.",
                      f"Las opciones de una decisión del capítulo {number}, lado a lado."),
        "items": items,
    }


def infographic(data: Dict[str, Any], fm: Any) -> str:
    language = t.lang(fm)
    book_url = getattr(fm, "book_url", None)
    wanted = getattr(fm, "decisions", 1)
    blocks = []
    for chapter in chapters(data, getattr(fm, "chapters", None)):
        out = [f"## {t.pick(language, 'Chapter', 'Capítulo')} {chapter.get('number')}: {chapter.get('title', '')}", ""]
        figures = [steps(chapter, book_url, language), cycle(chapter, book_url, language)]
        decisions = [d for d in chapter.get("decisions", []) if d.get("options")][:wanted]
        figures += [compare(chapter, d, i, book_url, language) for i, d in enumerate(decisions, start=1)]
        figures = [f for f in figures if f]
        if not figures:
            continue
        for figure in figures:
            out += [_diagram(figure), ""]
        blocks.append("\n".join(out).rstrip())
    if not blocks:
        return t.note(language, "Nothing to draw: the study file has no sections, takeaway or decisions for these chapters.",
                      "Nada que dibujar: el archivo de estudio no tiene secciones, idea clave ni decisiones para estos capítulos.")
    return "\n\n".join(blocks)
