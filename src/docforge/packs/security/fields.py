"""Frontmatter fields of the security pack's types."""

from __future__ import annotations

from docforge.packs.security.control_matrix import ControlMatrixFields
from docforge.packs.security.detection_spec import DetectionSpecFields
from docforge.packs.security.disclosure_policy import DisclosurePolicyFields
from docforge.packs.security.exercise_plan import ExercisePlanFields
from docforge.packs.security.incident_report import IncidentReportFields
from docforge.packs.security.ir_playbook import IrPlaybookFields
from docforge.packs.security.security_requirements import SecurityRequirementsFields
from docforge.packs.security.threat_model import ThreatModelFields

FIELDS = {
    "threat-model": ThreatModelFields,
    "control-matrix": ControlMatrixFields,
    "security-requirements": SecurityRequirementsFields,
    "detection-spec": DetectionSpecFields,
    "ir-playbook": IrPlaybookFields,
    "exercise-plan": ExercisePlanFields,
    "incident-report": IncidentReportFields,
    "disclosure-policy": DisclosurePolicyFields,
}
