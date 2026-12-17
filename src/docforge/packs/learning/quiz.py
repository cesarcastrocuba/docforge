"""Quiz, doc type ``quiz``: multiple-choice questions built from a book's own words.

The questions come ready in the book's study data (``handbookforge study``, ``questions`` of each
chapter, made by ``handbookforge.practice`` with the option order fixed by its ``--seed``), so the
book's site and this document ask the same ones. No question is written by hand or by a model:
terms (a meaning with the term blanked out), pitfalls (which remedy avoids it) and decisions
(which option fits a situation). Each question carries its ``context`` (the section it comes
from) and its ``explanation`` (the book's own words).

``<!-- quiz -->`` writes the questions and ``<!-- quiz-answers -->`` the key, each answer with its
explanation and its section (linked to the book with ``book_url``). The ``viewer`` format plays
the quiz in the browser (``quiz`` mode of DesignForge's viewer).

Frontmatter, besides the shared ``study``, ``chapters``, ``book``, ``edition`` and ``book_url``:
``questions`` (kinds; default all three) and ``per_chapter`` (default 10).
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
    load_study,
    section_link,
)

QUESTIONS_MARKER = "<!-- quiz -->"
ANSWERS_MARKER = "<!-- quiz-answers -->"
KINDS = ("terms", "pitfalls", "decisions")
LETTERS = "ABCDEF"


class QuizFields(LearningFields):
    questions: List[str] = Field(default_factory=lambda: list(KINDS), description="Kinds of question: terms, pitfalls, decisions")
    per_chapter: int = Field(10, ge=1, le=60, description="Questions per chapter at most")

    @field_validator("questions", mode="before")
    @classmethod
    def _kinds(cls, value: Any) -> List[str]:
        kinds = list(t.items(value)) if value is not None else list(KINDS)
        unknown = [kind for kind in kinds if kind not in KINDS]
        if unknown:
            raise ValueError(f"unknown question kinds {', '.join(unknown)}; use {', '.join(KINDS)}")
        return kinds


def build_questions(data: Dict[str, Any], frontmatter: Any) -> List[Dict[str, Any]]:
    """The study data's questions of the chosen chapters and kinds; at most ``per_chapter`` each."""
    kinds = getattr(frontmatter, "questions", None) or list(KINDS)
    limit = int(getattr(frontmatter, "per_chapter", 10) or 10)
    book_url = getattr(frontmatter, "book_url", None)
    out: List[Dict[str, Any]] = []
    for chapter in chapters(data, getattr(frontmatter, "chapters", None)):
        chosen = [q for q in chapter.get("questions", []) if q.get("kind") in kinds][:limit]
        for given in chosen:
            where = given.get("where")
            item: Dict[str, Any] = {
                "kind": given["kind"],
                "chapter": chapter.get("number"),
                "chapter_title": chapter.get("title", ""),
                "context": given.get("context", ""),
                "question": given["question"],
                "options": list(given["options"]),
                "answer": int(given["answer"]),
                "explanation": given.get("explanation", ""),
                "section": str((where or {}).get("section") or chapter.get("number")),
                "cite": cite(chapter, where, book_url),
            }
            link = section_link(chapter, where, book_url)
            if link:
                item["link"] = link
            out.append(item)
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
        if question.get("context"):
            lines += [f"*{question['context']}*", ""]
        lines += [f"**{number}.** {question['question']}", ""]
        lines += [f"{LETTERS[i]}. {option}  " for i, option in enumerate(question["options"])]
        lines.append("")
    return "\n".join(lines).rstrip()


def render_answers(questions: List[Dict[str, Any]], language: str) -> str:
    if not questions:
        return ""
    headers = (["Pregunta", "Respuesta", "Por qué", "Sección"] if t.spanish(language)
               else ["Question", "Answer", "Why", "Section"])
    rows = [
        [str(number), f"{LETTERS[q['answer']]}. {q['options'][q['answer']]}",
         " / ".join(line for line in str(q.get("explanation", "")).splitlines() if line.strip()), q["cite"]]
        for number, q in enumerate(questions, start=1)
    ]
    return t.table(headers, rows, t.pick(language, "Answer key", "Clave de respuestas"), "tbl-quiz-answers",
                   aligns=["right", "left", "left", "left"])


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
