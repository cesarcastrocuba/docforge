"""Depth review for architecture documents: what a review board would ask for.

``docforge lint`` reports these as warnings; they never block a build or a
publish. ``docforge validate`` checks that a document is well formed; this
module checks that it says enough: an ADR that weighs one option, a SAD whose
sections are one line each, a threat model without trust boundaries. Each rule
names the gap and what would close it.
"""

from __future__ import annotations

import re
from typing import Callable, Dict, List, Optional, Tuple

Finding = Tuple[str, str]

# Words below which a whole document of the type reads as an outline. Code and
# diagram blocks are not counted.
MIN_WORDS: Dict[str, int] = {
    "sad": 2500,
    "adr": 450,
    "rfc": 900,
    "tech-eval": 500,
    "threat-model": 600,
    "interface-spec": 600,
    "readiness": 400,
    "arch-vision": 700,
    "migration-plan": 700,
    "bcdr": 600,
    "lld": 800,
    "data-architecture": 700,
    "reference-arch": 700,
}
# arc42 sections that a review board expects to hold more than a sentence or two.
SAD_SECTION_MIN_WORDS = 60
SAD_SECTIONS = (
    ("introduction and goals", r"introduction\s+and\s+goals|introducci[oó]n\s+y\s+metas"),
    ("architecture constraints", r"architecture\s+constraints|restricciones"),
    ("context and scope", r"context\s+and\s+scope|alcance\s+y\s+contexto"),
    ("solution strategy", r"solution\s+strategy|estrategia\s+de\s+soluci[oó]n"),
    ("building block view", r"building\s+block\s+view|vista\s+de\s+bloques"),
    ("runtime view", r"runtime\s+view|vista\s+de\s+ejecuci[oó]n"),
    ("deployment view", r"deployment\s+view|vista\s+de\s+despliegue"),
    ("cross-cutting concepts", r"cross-?cutting\s+concepts|conceptos\s+transversales"),
    ("quality requirements", r"quality\s+requirements|requisitos\s+de\s+calidad"),
    ("risks and technical debts", r"risks\s+and\s+technical\s+debts?|riesgos\s+y\s+deuda"),
    ("glossary", r"glossary|glosario"),
)
FENCE = re.compile(r"^```.*?^```", re.S | re.M)
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*(?:\{[^}]*\})?\s*$", re.M)


def _prose(markdown: str) -> str:
    """The text a reader reads: prose and hand-written table cells, without code,
    diagrams, comments or table rules. Tables a type generates from its data
    files are markers in the draft, so they never count."""
    text = FENCE.sub("", markdown)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return "\n".join(line for line in text.splitlines() if not re.fullmatch(r"\s*\|[\s:|-]*", line))


def _words(text: str) -> int:
    return len(re.findall(r"[A-Za-zÀ-ÿ0-9][\w'’-]*", text))


def _section(markdown: str, pattern: str) -> Optional[str]:
    """The text under the first heading matching ``pattern``, to the next heading of its level or higher."""
    headings = list(HEADING.finditer(markdown))
    for index, match in enumerate(headings):
        if re.search(pattern, match.group(2), re.I):
            level = len(match.group(1))
            end = next((h.start() for h in headings[index + 1:] if len(h.group(1)) <= level), len(markdown))
            return markdown[match.end():end]
    return None


def _items(section: Optional[str]) -> int:
    """Options listed as bullets or as subheadings."""
    if not section:
        return 0
    bullets = re.findall(r"^\s{0,3}[-*+]\s+\S", section, re.M)
    headings = re.findall(r"^#{2,6}\s+\S", section, re.M)
    return max(len(bullets), len(headings))


def _length(doc_type: str, markdown: str) -> List[Finding]:
    floor = MIN_WORDS.get(doc_type)
    count = _words(_prose(markdown))
    if floor and count < floor:
        return [("depth_thin", f"{count} words of prose; a {doc_type} document that a review board approves usually has "
                 f"at least {floor}. Say why, for whom and with what evidence, not only what.")]
    return []


def _adr(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    options = _items(_section(markdown, r"considered\s+options|opciones\s+consideradas"))
    if options and options < 3:
        found.append(("depth_adr_options", f"{options} considered option(s); weigh at least three, "
                      "doing nothing or the current approach included."))
    if not _section(markdown, r"decision\s+drivers|factores"):
        found.append(("depth_adr_drivers", "No decision drivers: list the forces that rank the options."))
    consequences = _section(markdown, r"consequences|consecuencias") or ""
    if not re.search(r"\bbad\b|\bmalo\b|negative|negativ|cost|coste", consequences, re.I):
        found.append(("depth_adr_consequences", "The consequences name no cost or downside; "
                      "every decision gives something up."))
    if not _section(markdown, r"confirmation|confirmaci[oó]n"):
        found.append(("depth_adr_confirmation", "No confirmation: say how compliance with the decision is checked."))
    if not re.search(r"pros?\s+and\s+cons|ventajas|good,|bad,", markdown, re.I):
        found.append(("depth_adr_pros_cons", "Options have no pros and cons; give each its evidence."))
    return found


def _sad(markdown: str) -> List[Finding]:
    thin = []
    for name, pattern in SAD_SECTIONS:
        section = _section(markdown, pattern)
        if section is not None and _words(_prose(section)) < SAD_SECTION_MIN_WORDS:
            thin.append(name)
    found: List[Finding] = []
    if thin:
        found.append(("depth_sad_sections", "Sections with fewer than "
                      f"{SAD_SECTION_MIN_WORDS} words: {', '.join(thin)}."))
    quality = _section(markdown, r"quality\s+requirements|requisitos\s+de\s+calidad") or ""
    if not re.search(r"stimulus|est[ií]mulo", quality, re.I):
        found.append(("depth_sad_scenarios", "Quality requirements have no scenarios with source, stimulus, "
                      "environment, artifact, response and response measure."))
    runtime = _section(markdown, r"runtime\s+view|vista\s+de\s+ejecuci[oó]n") or ""
    if runtime and not re.search(r"fail|timeout|error|outage|fallo|ca[ií]da", runtime, re.I):
        found.append(("depth_sad_failure", "The runtime view shows no failure path; add one scenario "
                      "where a dependency fails."))
    risks = _section(markdown, r"risks\s+and\s+technical|riesgos") or ""
    if risks and not re.search(r"owner|responsable", risks, re.I):
        found.append(("depth_sad_risk_owner", "Risks have no owner; name who acts on each one."))
    return found


def _rfc(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    alternatives = _items(_section(markdown, r"alternatives|alternativas"))
    if alternatives < 3:
        found.append(("depth_rfc_alternatives", f"{alternatives} alternative(s); compare at least three, with trade-offs."))
    for name, pattern in (("unresolved questions", r"unresolved|open\s+questions|preguntas"),
                          ("rollout or migration", r"rollout|migration|despliegue|migraci[oó]n"),
                          ("security and privacy", r"security|seguridad")):
        if _section(markdown, pattern) is None:
            found.append(("depth_rfc_section", f"No section on {name}."))
    return found


def _threat_model(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    if not re.search(r"trust\s+boundar|frontera\s+de\s+confianza", markdown, re.I):
        found.append(("depth_threat_boundaries", "No trust boundaries: mark where data crosses from one "
                      "level of trust to another."))
    if not re.search(r"residual", markdown, re.I):
        found.append(("depth_threat_residual", "No residual risk: say what risk remains after each mitigation and who accepts it."))
    if _section(markdown, r"out\s+of\s+scope|assumptions|fuera\s+de\s+alcance|supuestos") is None:
        found.append(("depth_threat_scope", "No assumptions or out-of-scope section."))
    return found


def _interface_spec(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    for name, pattern in (("error responses", r"error|9457"), ("idempotency", r"idempoten"),
                          ("timeouts and retries", r"timeout|retr(y|ies)"), ("versioning", r"version"),
                          ("rate limits", r"rate\s+limit|throttl"), ("authentication", r"auth|mTLS|OAuth")):
        if not re.search(pattern, markdown, re.I):
            found.append(("depth_interface_gap", f"Nothing on {name}."))
    return found


def _readiness(markdown: str) -> List[Finding]:
    found: List[Finding] = []
    if not re.search(r"go/no-go|go\s*/\s*no\s*go|no-go", markdown, re.I):
        found.append(("depth_readiness_rule", "No go/no-go rule: say which items block the launch."))
    if not re.search(r"rollback|roll\s+back|marcha\s+atr[aá]s", markdown, re.I):
        found.append(("depth_readiness_rollback", "No rollback: say how the release is undone."))
    return found


CHECKS: Dict[str, Callable[[str], List[Finding]]] = {
    "adr": _adr,
    "sad": _sad,
    "rfc": _rfc,
    "threat-model": _threat_model,
    "interface-spec": _interface_spec,
    "readiness": _readiness,
}


def review(doc_type: str, markdown: str) -> List[Finding]:
    """``(rule, message)`` for every depth gap in a draft of ``doc_type``."""
    findings = _length(doc_type, markdown)
    check = CHECKS.get(doc_type)
    if check:
        findings += check(markdown)
    return findings
