"""Frontmatter fields of the learning pack's types."""

from __future__ import annotations

from docforge.packs.learning.flashcards import FlashcardsFields
from docforge.packs.learning.infographic import InfographicFields
from docforge.packs.learning.quiz import QuizFields
from docforge.packs.learning.reports import ReportFields

FIELDS = {
    "flashcards": FlashcardsFields,
    "quiz": QuizFields,
    "study-guide": ReportFields,
    "briefing": ReportFields,
    "executive-summary": ReportFields,
    "infographic": InfographicFields,
}
