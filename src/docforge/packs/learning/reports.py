"""Reports of the learning pack: study guide, briefing and executive summary.

Like the flashcards and the quiz, each report is assembled from a book's study data
(``handbookforge study``), never written by a model: it quotes the chapter callouts in the
book's own words and cites each section. The author writes only the short framing sections.

- ``study-guide`` (``<!-- study-guide -->``): per chapter, when to use it, its key takeaway, its
  outline, key terms, pitfalls with their remedies, decisions with their options and the review
  checklist.
- ``briefing`` (``<!-- briefing -->``): per chapter, the takeaway, the first ``items`` decisions and
  pitfalls and the first ``items`` checklist questions; one or two pages for a meeting.
- ``executive-summary`` (``<!-- executive-summary -->``): one row per chapter with the first
  sentence of its takeaway and how many decisions and pitfalls it holds.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pydantic import Field

from docforge.packs.architecture import tabular as t
from docforge.packs.learning.flashcards import LearningFields, check_study
from docforge.packs.learning.study import (
    StudyError,
    chapters,
    cite,
    last_sentence,
    load_study,
    section_link,
    term_where,
)

MARKERS = {
    "study-guide": "<!-- study-guide -->",
    "briefing": "<!-- briefing -->",
    "executive-summary": "<!-- executive-summary -->",
}


class ReportFields(LearningFields):
    items: int = Field(3, ge=1, le=20, description="briefing: decisions, pitfalls and checklist questions per chapter")


def first_sentence(text: str) -> str:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"“(])", (text or "").strip(), maxsplit=1)
    return parts[0].strip() if parts else ""


def _heading(language: str, chapter: Dict[str, Any], book_url: Optional[str]) -> str:
    return f"## {t.pick(language, 'Chapter', 'Capítulo')} {chapter.get('number')}: {chapter.get('title', '')}"


def _bullets(values: List[str]) -> List[str]:
    return [f"- {value}" for value in values if value]


def _options(decision: Dict[str, Any], language: str) -> str:
    parts = []
    for option in decision.get("options", []):
        when = option.get("choose_when")
        parts.append(f"**{option['option']}**: {t.pick(language, 'when', 'cuando')} {when}" if when else f"**{option['option']}**")
    return "; ".join(parts)


def _remedy(pitfall: Dict[str, Any]) -> str:
    return last_sentence(pitfall.get("fix") or pitfall.get("text") or "")


def _outline(chapter: Dict[str, Any], book_url: Optional[str]) -> List[str]:
    lines = []
    for section in chapter.get("sections", []):
        if not isinstance(section, dict) or section.get("level", 2) != 2:
            continue
        label = f"{section.get('section', '')} {section.get('title', '')}".strip()
        link = section_link(chapter, section if section.get("id") else None, book_url) if section.get("id") else None
        lines.append(f"- [{label}]({link})" if link else f"- {label}")
    return lines


def study_guide(data: Dict[str, Any], fm: Any) -> str:
    language = t.lang(fm)
    book_url = getattr(fm, "book_url", None)
    blocks: List[str] = []
    for chapter in chapters(data, getattr(fm, "chapters", None)):
        number = chapter.get("number")
        out = [_heading(language, chapter, book_url), ""]
        if chapter.get("when_to_use"):
            out += [f"### {t.pick(language, 'Use this chapter when', 'Usa este capítulo cuando')}", ""]
            out += _bullets(chapter["when_to_use"]) + [""]
        if chapter.get("key_takeaway"):
            out += [f"### {t.pick(language, 'Key takeaway', 'Idea clave')}", "", f"> {chapter['key_takeaway']}", ""]
        outline = _outline(chapter, book_url)
        if outline:
            out += [f"### {t.pick(language, 'Outline', 'Estructura')}", ""] + outline + [""]
        terms = chapter.get("terms", [])
        if terms:
            out += [f"### {t.pick(language, 'Key terms', 'Términos clave')}", ""]
            rows = [[term["term"], term["meaning"], cite(chapter, term_where(chapter, term), book_url)] for term in terms]
            out += [t.table([t.pick(language, "Term", "Término"), t.pick(language, "Meaning", "Significado"),
                             t.pick(language, "Section", "Sección")],
                            rows, t.pick(language, f"Key terms of chapter {number}", f"Términos clave del capítulo {number}"),
                            f"tbl-guide-terms-{number}"), ""]
        pitfalls = chapter.get("pitfalls", [])
        if pitfalls:
            out += [f"### {t.pick(language, 'Common pitfalls', 'Errores comunes')}", ""]
            rows = [[p["name"], _remedy(p), cite(chapter, p.get("where"), book_url)] for p in pitfalls]
            out += [t.table([t.pick(language, "Pitfall", "Error"), t.pick(language, "Remedy", "Remedio"),
                             t.pick(language, "Section", "Sección")], rows,
                            t.pick(language, f"Pitfalls of chapter {number}", f"Errores comunes del capítulo {number}"),
                            f"tbl-guide-pitfalls-{number}"), ""]
        decisions = [d for d in chapter.get("decisions", []) if d.get("question") and d.get("options")]
        if decisions:
            out += [f"### {t.pick(language, 'Decisions', 'Decisiones')}", ""]
            rows = [[d["question"], _options(d, language), cite(chapter, d.get("where"), book_url)] for d in decisions]
            out += [t.table([t.pick(language, "Decision", "Decisión"), t.pick(language, "Options", "Opciones"),
                             t.pick(language, "Section", "Sección")], rows,
                            t.pick(language, f"Decisions of chapter {number}", f"Decisiones del capítulo {number}"),
                            f"tbl-guide-decisions-{number}"), ""]
        if chapter.get("review_checklist"):
            out += [f"### {t.pick(language, 'Review checklist', 'Lista de revisión')}", ""]
            out += [f"- ☐ {item}" for item in chapter["review_checklist"]] + [""]
        blocks.append("\n".join(out).rstrip())
    return "\n\n".join(blocks) or _empty(language)


def briefing(data: Dict[str, Any], fm: Any) -> str:
    language = t.lang(fm)
    book_url = getattr(fm, "book_url", None)
    limit = int(getattr(fm, "items", 3) or 3)
    blocks: List[str] = []
    for chapter in chapters(data, getattr(fm, "chapters", None)):
        out = [_heading(language, chapter, book_url), ""]
        if chapter.get("key_takeaway"):
            out += [f"**{t.pick(language, 'In one paragraph', 'En un párrafo')}.** {chapter['key_takeaway']}", ""]
        decisions = [d for d in chapter.get("decisions", []) if d.get("question") and d.get("options")][:limit]
        if decisions:
            out += [f"**{t.pick(language, 'Decisions to make', 'Decisiones que tomar')}**", ""]
            out += [f"- {d['question']} {_options(d, language)} ({cite(chapter, d.get('where'), book_url)})" for d in decisions]
            out.append("")
        pitfalls = chapter.get("pitfalls", [])[:limit]
        if pitfalls:
            out += [f"**{t.pick(language, 'Pitfalls to avoid', 'Errores que evitar')}**", ""]
            out += [f"- **{p['name']}.** {_remedy(p)} ({cite(chapter, p.get('where'), book_url)})" for p in pitfalls]
            out.append("")
        checklist = chapter.get("review_checklist", [])[:limit]
        if checklist:
            out += [f"**{t.pick(language, 'Ask before signing off', 'Antes de aprobar, pregunta')}**", ""]
            out += [f"- ☐ {item}" for item in checklist]
        blocks.append("\n".join(out).rstrip())
    return "\n\n".join(blocks) or _empty(language)


def executive_summary(data: Dict[str, Any], fm: Any) -> str:
    language = t.lang(fm)
    book_url = getattr(fm, "book_url", None)
    rows = []
    for chapter in chapters(data, getattr(fm, "chapters", None)):
        link = section_link(chapter, None, book_url)
        title = f"{chapter.get('number')}. {chapter.get('title', '')}"
        rows.append([
            f"[{title}]({link})" if link else title,
            first_sentence(chapter.get("key_takeaway", "")),
            str(len([d for d in chapter.get("decisions", []) if d.get("question")])),
            str(len(chapter.get("pitfalls", []))),
        ])
    if not rows:
        return _empty(language)
    return t.table(
        [t.pick(language, "Chapter", "Capítulo"), t.pick(language, "What it says", "Qué dice"),
         t.pick(language, "Decisions", "Decisiones"), t.pick(language, "Pitfalls", "Errores")],
        rows,
        t.pick(language, "The book chapter by chapter", "El libro capítulo a capítulo"),
        "tbl-executive-summary",
        aligns=["left", "left", "right", "right"],
    )


def _empty(language: str) -> str:
    return t.note(language, "Nothing to show: the study file has no entries for these chapters.",
                  "Nada que mostrar: el archivo de estudio no tiene entradas para estos capítulos.")


BUILDERS: Dict[str, Callable[[Dict[str, Any], Any], str]] = {
    "study-guide": study_guide,
    "briefing": briefing,
    "executive-summary": executive_summary,
}


def expand_reports(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    doc_type = getattr(frontmatter, "doc_type", "")
    marker = MARKERS.get(doc_type)
    if marker is None or marker not in markdown:
        return markdown
    from docforge.packs import PackError

    try:
        data = load_study(frontmatter, draft_path, root)
    except StudyError as error:
        raise PackError(str(error)) from error
    return markdown.replace(marker, BUILDERS[doc_type](data, frontmatter))


def check_report(ir: Any, root: Optional[Path], report: Any) -> None:
    doc_type = getattr(ir.frontmatter, "doc_type", "")
    say = t.Reporter(report)
    data = check_study(ir, root, say, doc_type.replace("-", "_"))
    if data is None:
        return
    if not chapters(data, getattr(ir.frontmatter, "chapters", None)):
        say.warning(f"{doc_type.replace('-', '_')}_empty", "The chosen chapters are not in the study file")
