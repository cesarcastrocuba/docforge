"""Validation checks of the security pack."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict

from docforge.packs.architecture.checks import check_standards_stated
from docforge.packs.security.control_matrix import check_control_matrix
from docforge.packs.security.detection_spec import check_detection_spec
from docforge.packs.security.disclosure_policy import check_disclosure_policy
from docforge.packs.security.exercise_plan import check_exercise_plan
from docforge.packs.security.incident_report import check_incident_report
from docforge.packs.security.ir_playbook import check_ir_playbook
from docforge.packs.security.security_requirements import check_security_requirements
from docforge.packs.security.threat_model import check_threat_model

TYPE_CHECKS: Dict[str, Callable[[Any, Any, Any], None]] = {
    "threat-model": check_threat_model,
    "control-matrix": check_control_matrix,
    "security-requirements": check_security_requirements,
    "detection-spec": check_detection_spec,
    "ir-playbook": check_ir_playbook,
    "exercise-plan": check_exercise_plan,
    "incident-report": check_incident_report,
    "disclosure-policy": check_disclosure_policy,
}


def check(*, ir: Any, output_dir: Path, root: Any, report: Any, generate_previews: bool = True) -> None:
    """Run the security pack's checks for the document's type."""
    check_standards_stated(ir, root, report)
    type_check = TYPE_CHECKS.get(getattr(ir.frontmatter, "doc_type", ""))
    if type_check is not None:
        type_check(ir, root, report)


CHECKS = [check]
