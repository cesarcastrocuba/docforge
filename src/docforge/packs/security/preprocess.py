"""Markdown transforms of the security pack, run after data binding."""

from __future__ import annotations

from docforge.packs.architecture.standards import expand_standards
from docforge.packs.security.control_matrix import expand_control_matrix
from docforge.packs.security.detection_spec import expand_detection_spec
from docforge.packs.security.disclosure_policy import expand_disclosure_policy
from docforge.packs.security.exercise_plan import expand_exercise_plan
from docforge.packs.security.incident_report import expand_incident_report
from docforge.packs.security.ir_playbook import expand_ir_playbook
from docforge.packs.security.security_requirements import expand_security_requirements
from docforge.packs.security.threat_model import expand_threat_model_tables

PREPROCESSORS = [
    expand_standards,
    expand_threat_model_tables,
    expand_control_matrix,
    expand_security_requirements,
    expand_detection_spec,
    expand_ir_playbook,
    expand_exercise_plan,
    expand_incident_report,
    expand_disclosure_policy,
]
