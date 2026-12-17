"""Validation checks of the learning pack."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict

from docforge.packs.learning.flashcards import check_flashcards
from docforge.packs.learning.quiz import check_quiz

TYPE_CHECKS: Dict[str, Callable[[Any, Any, Any], None]] = {
    "flashcards": check_flashcards,
    "quiz": check_quiz,
}


def check(*, ir: Any, output_dir: Path, root: Any, report: Any, generate_previews: bool = True) -> None:
    """Run the learning pack's checks for the document's type."""
    type_check = TYPE_CHECKS.get(getattr(ir.frontmatter, "doc_type", ""))
    if type_check is not None:
        type_check(ir, root, report)


CHECKS = [check]
