"""Quiz, doc type ``quiz``: multiple-choice questions built from a book's own words.

No question is written by hand or by a model. Three kinds come from the study data:

- ``terms``: a glossary meaning; which term is it? The wrong options are other terms of the same
  chapter (the glossary's neighbours when the chapter has too few).
- ``pitfalls``: a pitfall's name; which practice avoids it? The right option is the remedy (the
  last sentence of the callout); the wrong ones are other pitfalls' remedies of the chapter.
- ``decisions``: a decision callout and one "choose when" situation; which option fits? The
  options are the callout's own.

Options are shuffled with a generator fixed by ``seed`` and the question, so the same edition
and seed always give the same quiz. ``<!-- quiz -->`` writes the questions and ``<!-- quiz-answers
-->`` the key, each answer citing its section (linked to the book with ``book_url``). The
``viewer`` format plays the quiz in the browser (``quiz`` mode of DesignForge's viewer).

Frontmatter, besides the shared ``study``, ``chapters``, ``book``, ``edition`` and ``book_url``:
``questions`` (kinds; default all three), ``per_chapter`` (default 10) and ``seed`` (default 1).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import Field, field_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.learning.flashcards import LearningFields, check_study
from docforge.packs.learning.study import (
    StudyError,
    chapters,
    cite,
    last_sentence,
    load_study,
    rng,
    section_link,
    term_where,
)

QUESTIONS_MARKER = "<!-- quiz -->"
ANSWERS_MARKER = "<!-- quiz-answers -->"
KINDS = ("terms", "pitfalls", "decisions")
LETTERS = "ABCDEF"
CHOICES = 4


class QuizFields(LearningFields):
    questions: List[str] = Field(default_factory=lambda: list(KINDS), description="Kinds of question: terms, pitfalls, decisions")
    per_chapter: int = Field(10, ge=1, le=60, description="Questions per chapter at most")
    seed: int = Field(1, description="Fixes the order of questions and options; change it for another version of the quiz")

    @field_validator("questions", mode="before")
    @classmethod
    def _kinds(cls, value: Any) -> List[str]:
        kinds = list(t.items(value)) if value is not None else list(KINDS)
        unknown = [kind for kind in kinds if kind not in KINDS]
        if unknown:
            raise ValueError(f"unknown question kinds {', '.join(unknown)}; use {', '.join(KINDS)}")
        return kinds


def masked_meaning(term: str, meaning: str) -> str:
    """A glossary meaning that does not give the term away.

    An acronym's meaning often opens with its expansion ("Authenticator assurance level: ..."),
    which is dropped; the term itself (and its parenthesised short form) is blanked out.
    """
    import re

    short = re.sub(r"\s*\(.*?\)\s*", " ", term).strip()
    names = {term, short, *re.findall(r"\(([^)]+)\)", term)}
    if ":" in meaning:
        head, rest = meaning.split(":", 1)
        if len(head.split()) <= 8 and rest.strip():
            meaning = rest.strip()
            meaning = meaning[0].upper() + meaning[1:]
    for name in sorted((n for n in names if n), key=len, reverse=True):
        meaning = re.sub(rf"(?<![\w-]){re.escape(name)}(?![\w-])", "____", meaning, flags=re.IGNORECASE)
    return meaning


def _pick_others(pool: List[str], right: str, count: int, generator) -> List[str]:
    others = [item for item in dict.fromkeys(pool) if item and item != right]
    generator.shuffle(others)
    return others[:count]


def _question(kind, prompt, right, wrong, chapter, where, generator, book_url, language) -> Optional[Dict[str, Any]]:
    if len(wrong) < 1:
        return None
    options = [right, *wrong]
    generator.shuffle(options)
    item: Dict[str, Any] = {
        "kind": kind,
        "chapter": chapter.get("number"),
        "chapter_title": chapter.get("title", ""),
        "question": prompt,
        "options": options,
        "answer": options.index(right),
        "section": str((where or {}).get("section") or chapter.get("number")),
        "cite": cite(chapter, where, book_url),
    }
    link = section_link(chapter, where, book_url)
    if link:
        item["link"] = link
    return item


def build_questions(data: Dict[str, Any], frontmatter: Any) -> List[Dict[str, Any]]:
    """The quiz's questions, chapter by chapter; at most ``per_chapter`` each, kinds taken in turn."""
    language = t.lang(frontmatter)
    kinds = getattr(frontmatter, "questions", None) or list(KINDS)
    seed = int(getattr(frontmatter, "seed", 1) or 1)
    limit = int(getattr(frontmatter, "per_chapter", 10) or 10)
    book_url = getattr(frontmatter, "book_url", None)
    glossary = [term["term"] for term in data.get("glossary", [])]
    out: List[Dict[str, Any]] = []
    for chapter in chapters(data, getattr(frontmatter, "chapters", None)):
        number = chapter.get("number")
        by_kind: Dict[str, List[Dict[str, Any]]] = {kind: [] for kind in kinds}
        if "terms" in kinds:
            terms = chapter.get("terms", [])
            names = [term["term"] for term in terms]
            for term in terms:
                generator = rng(seed, number, "terms", term["term"])
                wrong = _pick_others(names, term["term"], CHOICES - 1, generator)
                if len(wrong) < CHOICES - 1 and term["term"] in glossary:
                    at = glossary.index(term["term"])
                    nearby = glossary[max(0, at - 6): at] + glossary[at + 1: at + 7]
                    wrong += _pick_others([n for n in nearby if n not in wrong], term["term"], CHOICES - 1 - len(wrong), generator)
                meaning = masked_meaning(term["term"], term["meaning"])
                prompt = t.pick(language, f"Which term is this? {meaning}", f"¿Qué término es este? {meaning}")
                question = _question("terms", prompt, term["term"], wrong, chapter, term_where(chapter, term), generator, book_url, language)
                if question:
                    by_kind["terms"].append(question)
        if "pitfalls" in kinds:
            pitfalls = chapter.get("pitfalls", [])
            remedies = [last_sentence(p.get("fix") or p["text"]) for p in pitfalls]
            for pitfall, remedy in zip(pitfalls, remedies, strict=True):
                generator = rng(seed, number, "pitfalls", pitfall["name"])
                wrong = _pick_others(remedies, remedy, CHOICES - 1, generator)
                prompt = t.pick(
                    language,
                    f"Which practice avoids this pitfall: {pitfall['name']}?",
                    f"¿Qué práctica evita este error: {pitfall['name']}?",
                )
                question = _question("pitfalls", prompt, remedy, wrong, chapter, pitfall.get("where"), generator, book_url, language)
                if question:
                    by_kind["pitfalls"].append(question)
        if "decisions" in kinds:
            for decision in chapter.get("decisions", []):
                options = [o for o in decision.get("options", []) if o.get("option") and o.get("choose_when")]
                if len(options) < 2:
                    continue
                generator = rng(seed, number, "decisions", decision.get("question", ""))
                chosen = generator.choice(options)
                names = [o["option"] for o in decision["options"] if o.get("option")]
                wrong = [name for name in names if name != chosen["option"]][: CHOICES - 1]
                prompt = t.pick(
                    language,
                    f"{decision['question']} Which option fits when: {chosen['choose_when']}?",
                    f"{decision['question']} ¿Qué opción encaja cuando: {chosen['choose_when']}?",
                )
                question = _question("decisions", prompt, chosen["option"], wrong, chapter, decision.get("where"), generator, book_url, language)
                if question:
                    by_kind["decisions"].append(question)
        # Kinds in turn, so a short quiz still asks a bit of everything; then a fixed shuffle.
        mixed: List[Dict[str, Any]] = []
        while any(by_kind.values()) and len(mixed) < limit:
            for kind in kinds:
                if by_kind[kind] and len(mixed) < limit:
                    mixed.append(by_kind[kind].pop(0))
        rng(seed, number, "order").shuffle(mixed)
        out.extend(mixed)
    return out


def render_questions(questions: List[Dict[str, Any]], language: str) -> str:
    if not questions:
        return t.note(language, "No questions: the study file has no entries for these chapters and kinds.",
                      "Sin preguntas: el archivo de estudio no tiene entradas para estos capítulos y tipos.")
    lines: List[str] = []
    chapter = None
    for number, question in enumerate(questions, start=1):
        if question["chapter"] != chapter:
            chapter = question["chapter"]
            lines += [f"## {t.pick(language, 'Chapter', 'Capítulo')} {chapter}: {question['chapter_title']}", ""]
        lines += [f"**{number}.** {question['question']}", ""]
        lines += [f"{LETTERS[i]}. {option}  " for i, option in enumerate(question["options"])]
        lines.append("")
    return "\n".join(lines).rstrip()


def render_answers(questions: List[Dict[str, Any]], language: str) -> str:
    if not questions:
        return ""
    headers = ["Pregunta", "Respuesta", "Sección"] if t.spanish(language) else ["Question", "Answer", "Section"]
    rows = [
        [str(number), f"{LETTERS[q['answer']]}. {q['options'][q['answer']]}", q["cite"]]
        for number, q in enumerate(questions, start=1)
    ]
    return t.table(headers, rows, t.pick(language, "Answer key", "Clave de respuestas"), "tbl-quiz-answers",
                   aligns=["right", "left", "left"])


def expand_quiz(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    if getattr(frontmatter, "doc_type", "") != "quiz":
        return markdown
    if QUESTIONS_MARKER not in markdown and ANSWERS_MARKER not in markdown:
        return markdown
    from docforge.packs import PackError

    try:
        data = load_study(frontmatter, draft_path, root)
    except StudyError as error:
        raise PackError(str(error)) from error
    questions = build_questions(data, frontmatter)
    language = t.lang(frontmatter)
    markdown = markdown.replace(QUESTIONS_MARKER, render_questions(questions, language))
    return markdown.replace(ANSWERS_MARKER, render_answers(questions, language))


def check_quiz(ir: Any, root: Optional[Path], report: Any) -> None:
    say = t.Reporter(report)
    data = check_study(ir, root, say, "quiz")
    if data is None:
        return
    questions = build_questions(data, ir.frontmatter)
    if not questions:
        say.warning("quiz_empty", "No questions: the chosen chapters have no terms, pitfalls or decisions")
    if QUESTIONS_MARKER in (ir.markdown_content or "") and ANSWERS_MARKER not in (ir.markdown_content or ""):
        say.warning("quiz_answers_missing", "The quiz has no <!-- quiz-answers --> key")
    for question in questions:
        if len(question["options"]) < 3:
            say.warning(
                "quiz_few_options",
                f"Chapter {question['chapter']}: a {question['kind']} question has only {len(question['options'])} options",
            )
