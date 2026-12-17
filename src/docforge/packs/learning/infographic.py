"""The learning pack's infographic: a chapter at a glance, drawn with DiagramForge's
``infographic`` pack (DG-DEC-006) from a book's study data, with no AI.

The figures are made once, in HandbookForge (``handbookforge.infographic``, ``HF-DEC-010``), and
stored in the study data as ``chapters[].infographic``, so the book site's study page and this type
draw the same ones. ``<!-- infographic -->`` expands, per chapter, into ``diagram`` blocks:

- ``steps``: the chapter's numbered sections in reading order, each linked to its section.
- ``cycle``: the chapter's Key Takeaway split at its semicolons, linked to the chapter.
- ``compare``: the first ``decisions`` Decision & Trade-off callouts, one option per column with
  when to choose it and what follows.

Each item's ``where`` becomes a link to the section on ``book_url``. Pyramids, timelines and key
figures need facts the study data does not hold as structure (levels, dates, figures); the author
adds those as ``diagram`` blocks by hand, quoting the book.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import yaml
from pydantic import Field

from docforge.packs.architecture import tabular as t
from docforge.packs.learning.flashcards import LearningFields
from docforge.packs.learning.study import chapters, section_link


class InfographicFields(LearningFields):
    decisions: int = Field(1, ge=0, le=6, description="Decision & Trade-off callouts drawn per chapter")


def _diagram(payload: Dict[str, Any]) -> str:
    body = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True, default_flow_style=False, width=1000).rstrip()
    return f"```diagram\n{body}\n```"


def linked(figure: Dict[str, Any], chapter: Dict[str, Any], book_url: Optional[str]) -> Dict[str, Any]:
    """The study data's figure as a DiagramForge infographic: ``where`` becomes a link."""
    items = []
    for item in figure.get("items", []):
        out = {key: value for key, value in item.items() if key != "where"}
        link = section_link(chapter, item.get("where"), book_url)
        if link:
            out["link"] = link
        items.append(out)
    return {**figure, "items": items}


def chapter_figures(chapter: Dict[str, Any], decisions: int) -> List[Dict[str, Any]]:
    """The chapter's figures from the study data, with at most ``decisions`` compare figures."""
    figures: List[Dict[str, Any]] = []
    compares = 0
    for figure in chapter.get("infographic") or []:
        if figure.get("type") == "compare":
            if compares >= decisions:
                continue
            compares += 1
        figures.append(figure)
    return figures


def infographic(data: Dict[str, Any], fm: Any) -> str:
    language = t.lang(fm)
    book_url = getattr(fm, "book_url", None)
    wanted = getattr(fm, "decisions", 1)
    selected = chapters(data, getattr(fm, "chapters", None))
    if selected and not any("infographic" in chapter for chapter in selected):
        return t.note(language, "The study file has no infographic figures: write it again with "
                                "`handbookforge study` (HandbookForge 0.38.0 or later).",
                      "El archivo de estudio no tiene figuras de infografía: vuelve a escribirlo con "
                      "`handbookforge study` (HandbookForge 0.38.0 o posterior).")
    blocks = []
    for chapter in selected:
        figures = chapter_figures(chapter, wanted)
        if not figures:
            continue
        out = [f"## {t.pick(language, 'Chapter', 'Capítulo')} {chapter.get('number')}: {chapter.get('title', '')}", ""]
        for figure in figures:
            out += [_diagram(linked(figure, chapter, book_url)), ""]
        blocks.append("\n".join(out).rstrip())
    if not blocks:
        return t.note(language, "Nothing to draw: the study file has no sections, takeaway or decisions for these chapters.",
                      "Nada que dibujar: el archivo de estudio no tiene secciones, idea clave ni decisiones para estos capítulos.")
    return "\n\n".join(blocks)
