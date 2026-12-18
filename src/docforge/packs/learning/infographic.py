"""The learning pack's infographic: a chapter at a glance, from a book's study data, with no AI.

Posters (HandbookForge ``HF-DEC-014``, DesignForge ``DF-DEC-012``): when the study data carries
``chapters[].posters`` (HandbookForge 0.41.0 or later), ``<!-- infographic -->`` becomes one
DesignForge poster per chapter, in the model the frontmatter names (``model``: ``road``,
``cycle``, ``compare``, ``timeline`` or ``levels``, or a list of them, each on its own sheet) or
else the chapter's default. Every stop, option and moment links to its section on ``book_url``.
The book writes the facts of a timeline or levels poster in its ``study.yaml``, checked word for
word against the section; this type only draws them.

Older study data (``chapters[].infographic``, HandbookForge 0.38.0 to 0.40.0) is drawn as
before, with DiagramForge's ``infographic`` pack (DG-DEC-006):

The figures are made once, in HandbookForge (``handbookforge.infographic``, ``HF-DEC-010``), and
stored in the study data as ``chapters[].infographic``, so the book site's study page and this type
draw the same ones. ``<!-- infographic -->`` expands, per chapter, into ``diagram`` blocks:

- ``steps``: the chapter's numbered sections in reading order, each linked to its section.
- ``cycle``: the chapter's Key Takeaway split at its semicolons, linked to the chapter.
- the chapter's Decision & Trade-off questions as a short list, each linked to its section; and
  the first ``decisions`` of them (default none) as ``compare`` tables, one option per column with
  when to choose it and what follows.

The document is a one-page poster (owner review 2026-12-17: clear before complete): the steps run
across the top, the takeaway and the decisions sit side by side below.

Each item's ``where`` becomes a link to the section on ``book_url``. Pyramids, timelines and key
figures need facts the study data does not hold as structure (levels, dates, figures); the author
adds those as ``diagram`` blocks by hand, quoting the book.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Literal, Optional, Union

import yaml
from pydantic import Field, field_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.learning.flashcards import LearningFields
from docforge.packs.learning.study import chapters, section_link

MODELS = ("road", "cycle", "compare", "timeline", "levels")
Model = Literal["road", "cycle", "compare", "timeline", "levels"]


class InfographicFields(LearningFields):
    decisions: int = Field(0, ge=0, le=6, description="Decision & Trade-off callouts drawn as comparison tables per chapter (study data without posters only)")
    model: Optional[Union[Model, List[Model]]] = Field(
        None, description="Poster model, or a list of them, one sheet each: road, cycle, compare, timeline, levels (default: the chapter's own)")

    @field_validator("model", mode="before")
    @classmethod
    def _models(cls, value: Any) -> Any:
        if isinstance(value, list) and not value:
            return None
        return value


# The poster's look comes from the document's theme: DesignForge's site variables mapped to
# DocForge's ``--df-*`` ones (the poster adds its own six hues).
POSTER_VARIABLES = (
    ".site-poster{--canvas:var(--df-paper,#fff);--surface:var(--df-surface,#fff);--text:var(--df-text);"
    "--muted:var(--df-muted);--heading:var(--df-heading,var(--df-text));--accent:var(--df-accent);"
    "--border:var(--df-border,#ddd);--font-sans:var(--df-text-family);--font-display:var(--df-display-family);"
    "--callout-tip-accent:#107C10;--callout-warning-accent:#CE3901;margin:0 0 4mm}"
    ".df-poster-sheet{break-after:page}.df-poster-sheet:last-child{break-after:auto}"
)

WORDS = {
    "en": {"eyebrow": "Chapter {number}", "decision": "Decision",
           "source": "{book} · edition {edition} · chapter {number}", "plain": "{book} · chapter {number}",
           "hint": "Every element links to its section in the book"},
    "es": {"eyebrow": "Capítulo {number}", "decision": "Decisión",
           "source": "{book} · edición {edition} · capítulo {number}", "plain": "{book} · capítulo {number}",
           "hint": "Cada elemento enlaza con su sección en el libro"},
}


def poster_manifest(data: Dict[str, Any], chapter: Dict[str, Any], model: Optional[str],
                    book_url: Optional[str], language: str) -> Optional[Dict[str, Any]]:
    """The chapter's poster ``model`` (its default when None) as a ``designforge.poster/1`` manifest."""
    posters = chapter.get("posters") or {}
    name = model or posters.get("default")
    poster = (posters.get("models") or {}).get(name)
    if not poster:
        return None
    words = WORDS["es" if language.lower().startswith("es") else "en"]
    manifest = copy.deepcopy(poster)

    def linked(part: Dict[str, Any]) -> None:
        where = part.pop("where", None)
        link = section_link(chapter, where, book_url)
        if link:
            part["link"] = link

    for item in manifest.get("items") or []:
        linked(item)
        if isinstance(item.get("detail"), dict):
            linked(item["detail"])
    for other in manifest.get("others") or []:
        linked(other)
    book = data.get("book") or {}
    number = chapter.get("number")
    source = (words["source"] if book.get("edition") else words["plain"]).format(
        book=book.get("title", ""), edition=book.get("edition", ""), number=number)
    head: Dict[str, Any] = {"schema": "designforge.poster/1", "model": name, "language": language.split("_")[0],
                            "eyebrow": words["eyebrow"].format(number=number), "source": source}
    if book_url:
        head["hint"] = words["hint"]
    return {**head, **manifest}


def posters(data: Dict[str, Any], fm: Any, selected: List[Dict[str, Any]]) -> str:
    """One DesignForge poster per chapter and model, each on its own sheet."""
    from designforge import poster

    language = t.lang(fm)
    book_url = getattr(fm, "book_url", None)
    wanted = getattr(fm, "model", None)
    models: List[Optional[str]] = list(wanted) if isinstance(wanted, list) else [wanted]
    sheets = []
    for chapter in selected:
        for model in models:
            manifest = poster_manifest(data, chapter, model, book_url, language)
            if manifest is None:
                continue
            sheets.append(f'<div class="df-poster-sheet df-own-headings">{poster.poster_markup(manifest)}</div>')
    if not sheets:
        names = ", ".join(m for m in models if m) or "default"
        return t.note(language, f"No poster to draw: the study file has no {names} poster for these chapters.",
                      f"No hay póster que dibujar: el archivo de estudio no tiene el póster {names} de estos capítulos.")
    style = f"<style>{poster.poster_css()}{POSTER_VARIABLES}</style>"
    return "\n\n".join([style] + sheets)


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
    if any("posters" in chapter for chapter in selected):
        return posters(data, fm, selected)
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
        for figure in [f for f in figures if f.get("type") != "compare"]:
            out += [_diagram(linked(figure, chapter, book_url)), ""]
        questions = [d for d in chapter.get("decisions", []) if d.get("question")]
        if questions:
            out += [f"### {t.pick(language, 'Decisions this chapter frames', 'Decisiones que plantea el capítulo')}", ""]
            for decision in questions:
                where = decision.get("where") or {}
                link = section_link(chapter, where or None, book_url)
                text = f"[{decision['question']}]({link})" if link else decision["question"]
                out.append(f"- {text}" + (f" ({where['section']})" if where.get("section") else ""))
            out.append("")
        for figure in [f for f in figures if f.get("type") == "compare"]:
            out += [_diagram(linked(figure, chapter, book_url)), ""]
        blocks.append("\n".join(out).rstrip())
    if not blocks:
        return t.note(language, "Nothing to draw: the study file has no sections, takeaway or decisions for these chapters.",
                      "Nada que dibujar: el archivo de estudio no tiene secciones, idea clave ni decisiones para estos capítulos.")
    return "\n\n".join(blocks)
