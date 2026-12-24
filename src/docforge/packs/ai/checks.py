"""Validation checks of the AI pack."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict

from docforge.packs.ai.agent_mandate import check_agent_mandate
from docforge.packs.ai.impact_assessment import check_impact_assessment
from docforge.packs.architecture.checks import check_standards_stated

TYPE_CHECKS: Dict[str, Callable[[Any, Any, Any], None]] = {
    "ai-impact-assessment": check_impact_assessment,
    "agent-mandate": check_agent_mandate,
}


def check(*, ir: Any, output_dir: Path, root: Any, report: Any, generate_previews: bool = True) -> None:
    """Run the AI pack's checks for the document's type."""
    check_standards_stated(ir, root, report)
    type_check = TYPE_CHECKS.get(getattr(ir.frontmatter, "doc_type", ""))
    if type_check is not None:
        type_check(ir, root, report)


CHECKS = [check]
