"""Markdown transforms of the learning pack, run after data binding."""

from __future__ import annotations

from docforge.packs.learning.flashcards import expand_flashcards
from docforge.packs.learning.quiz import expand_quiz

PREPROCESSORS = [expand_flashcards, expand_quiz]
