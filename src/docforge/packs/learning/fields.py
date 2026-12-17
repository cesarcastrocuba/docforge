"""Frontmatter fields of the learning pack's types."""

from __future__ import annotations

from docforge.packs.learning.flashcards import FlashcardsFields
from docforge.packs.learning.quiz import QuizFields

FIELDS = {
    "flashcards": FlashcardsFields,
    "quiz": QuizFields,
}
