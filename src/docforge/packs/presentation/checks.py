"""Validation checks that only presentations need."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def check(
    *,
    ir: Any,
    output_dir: Path,
    root: Path | None,
    report: Any,
    generate_previews: bool = True,
) -> None:
    """Run the deck gate when the profile enables it."""
    if not ir.profile.checks.deck:
        return
    from docforge.validate.deck import DeckValidator

    DeckValidator().check(
        ir, output_dir, root, report, generate_previews=generate_previews
    )


CHECKS = [check]
