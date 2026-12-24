"""Depth review for AI documents: what an AI governance board would still ask for.

``docforge lint`` reports these as warnings; they never block a build or a publish.
"""

from __future__ import annotations

import re
from typing import Callable, Dict, List, Tuple

from docforge.packs.architecture.depth import prose, section, words

Finding = Tuple[str, str]


def _impact_assessment(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    parties = section(markdown, r"affected\s+parties|partes\s+afectadas") or ""
    if not re.search(r"spoke|interview|consult|conversation|represent|entrevist|conversaci|consejo|comit[eé]\s+de\s+empresa", parties, re.I):
        found.append(("depth_impact_participation", "The affected parties are described and not heard: say whom you spoke "
                      "to, or who represents them, and what they said."))
    if not re.search(r"alternative|without\s+(the\s+)?AI|no\s+AI|alternativa|sin\s+IA", markdown, re.I):
        found.append(("depth_impact_alternatives", "No alternatives: compare the use with a smaller one and with none."))
    failures = section(markdown, r"misuse|mal\s+uso|uso\s+indebido") or ""
    if words(prose(failures)) < 60:
        found.append(("depth_impact_misuse", "Little on failures and misuse: say how the system fails and how people "
                      "could use it for something it was not assessed for."))
    review_section = section(markdown, r"monitoring|seguimiento") or ""
    if not re.search(r"\d", review_section):
        found.append(("depth_impact_monitoring", "The monitoring has no figure: give each assumption of the approval a "
                      "measure and the value at which the use stops."))
    return found


def _agent_mandate(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    switch = section(markdown, r"off\s+switch|parada") or ""
    if not re.search(r"exercis|practis|practic|rehears|drill|ejercici|simulacro|ensay", switch, re.I):
        found.append(("depth_mandate_switch", "The off switch was never exercised: say when it is tried and how long it takes."))
    if not re.search(r"in\s+progress|unfinished|half[- ]done|en\s+curso|a\s+medias", switch, re.I):
        found.append(("depth_mandate_open_tasks", "Nothing on tasks in progress: say what happens to them when the agent stops."))
    validity = section(markdown, r"validity|vigencia") or ""
    if not re.search(r"model|tool|modelo|herramienta", validity, re.I):
        found.append(("depth_mandate_change", "Nothing on change: say which changes of model, tools or limits end the mandate early."))
    return found


MIN_WORDS: Dict[str, int] = {"ai-impact-assessment": 900, "agent-mandate": 250}

CHECKS: Dict[str, Callable[[str], List[Finding]]] = {
    "ai-impact-assessment": _impact_assessment,
    "agent-mandate": _agent_mandate,
}


def review(doc_type: str, markdown: str) -> List[Finding]:
    """``(rule, message)`` for every depth gap in a draft of ``doc_type``."""
    findings: List[Finding] = []
    floor = MIN_WORDS.get(doc_type)
    count = words(prose(markdown))
    if floor and count < floor:
        findings.append(("depth_thin", f"{count} words of prose; a {doc_type} document that a governance board approves "
                         f"usually has at least {floor}. Say why, for whom and with what evidence, not only what."))
    check = CHECKS.get(doc_type)
    if check:
        findings += check(markdown)
    return findings
