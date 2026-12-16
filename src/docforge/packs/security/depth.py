"""Depth review for security documents: what a security review would still ask for.

``docforge lint`` reports these as warnings; they never block a build or a publish.
"""

from __future__ import annotations

import re
from typing import Callable, Dict, List, Tuple

from docforge.packs.architecture.depth import prose, section, words

Finding = Tuple[str, str]


def _threat_model(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    if not re.search(r"trust\s+boundar|frontera\s+de\s+confianza|l[ií]mites?\s+de\s+confianza", markdown, re.I):
        found.append(("depth_threat_boundaries", "No trust boundaries: mark where data crosses from one "
                      "level of trust to another."))
    if not re.search(r"residual", markdown, re.I):
        found.append(("depth_threat_residual", "No residual risk: say what risk remains after each mitigation and who accepts it."))
    if section(markdown, r"out\s+of\s+scope|assumptions|fuera\s+de\s+alcance|supuestos") is None:
        found.append(("depth_threat_scope", "No assumptions or out-of-scope section."))
    return found


def _ir_playbook(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    if not re.search(r"escalat|escalad", markdown, re.I):
        found.append(("depth_playbook_escalation", "No escalation: say when the incident goes up a level and to whom."))
    if not re.search(r"evidence|chain\s+of\s+custody|evidencia|cadena\s+de\s+custodia", markdown, re.I):
        found.append(("depth_playbook_evidence", "Nothing on evidence: say what is preserved before containment changes it."))
    return found


def _detection_spec(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    if not re.search(r"false\s+positive|falsos?\s+positivos?", markdown, re.I):
        found.append(("depth_detection_false_positives", "No false positives: name the benign activity that looks the same."))
    if not re.search(r"blind\s+spot|puntos?\s+ciegos?", markdown, re.I):
        found.append(("depth_detection_blind_spots", "No blind spots: say what the detection cannot see."))
    return found


def _incident_report(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    if not re.search(r"root\s+cause|causa\s+ra[ií]z", markdown, re.I):
        found.append(("depth_incident_cause", "No root cause: say why the incident was possible, not only what happened."))
    if not re.search(r"corrective|acciones?\s+correctivas?", markdown, re.I):
        found.append(("depth_incident_actions", "No corrective actions with owners and dates."))
    return found


MIN_WORDS: Dict[str, int] = {
    "threat-model": 600,
    "ir-playbook": 500,
    "detection-spec": 450,
    "incident-report": 600,
    "exercise-plan": 500,
    "disclosure-policy": 400,
}

CHECKS: Dict[str, Callable[[str], List[Finding]]] = {
    "threat-model": _threat_model,
    "ir-playbook": _ir_playbook,
    "detection-spec": _detection_spec,
    "incident-report": _incident_report,
}


def _length(doc_type: str, markdown: str) -> List[Finding]:
    floor = MIN_WORDS.get(doc_type)
    count = words(prose(markdown))
    if floor and count < floor:
        return [("depth_thin", f"{count} words of prose; a {doc_type} document that a security review approves usually "
                 f"has at least {floor}. Say why, for whom and with what evidence, not only what.")]
    return []


def review(doc_type: str, markdown: str) -> List[Finding]:
    """``(rule, message)`` for every depth gap in a draft of ``doc_type``."""
    findings = _length(doc_type, markdown)
    check = CHECKS.get(doc_type)
    if check:
        findings += check(markdown)
    return findings
