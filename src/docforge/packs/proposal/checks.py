"""Validation checks that only proposals need."""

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
    """Run the proposal gate when the profile enables it."""
    if not ir.profile.checks.proposal:
        return
    from docforge.validate.proposal import ProposalValidator

    ProposalValidator().check(ir, root, report)


CHECKS = [check]
