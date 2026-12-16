"""Security requirements, doc type ``security-requirements``.

The security requirements of one application, traced to the OWASP Application Security
Verification Standard (ASVS) and checked against a target level (1, 2 or 3). ASVS 5.0.0 numbers
a requirement ``V<chapter>.<section>.<requirement>``, such as ``V6.2.1``; the document carries
the id and the author's own wording, never the standard's text.

``data.requirements`` holds ``id``, ``asvs``, ``requirement``, ``level``, ``status`` (``met``,
``partial``, ``not-met`` or ``not-applicable``), ``verification`` (``test``, ``review``,
``analysis`` or ``inspection``), ``evidence`` and ``owner``. ``<!-- requirements-summary -->``,
``<!-- requirements-table -->`` and ``<!-- requirements-gaps -->`` become tables.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.security.common import (
    CoverField,
    CoverMetaMixin,
    choices,
    ids_report,
    label,
    load,
    normalize,
)

ASVS_ID = re.compile(r"^V(\d{1,2})\.(\d{1,2})\.(\d{1,2})$")
STATUSES = {
    "met": ("Met", "Cumple"),
    "partial": ("Partially met", "Cumple en parte"),
    "not-met": ("Not met", "No cumple"),
    "not-applicable": ("Not applicable", "No aplica"),
}
STATUS_ALIASES = {"pass": "met", "yes": "met", "fail": "not-met", "no": "not-met", "n-a": "not-applicable", "na": "not-applicable"}
VERIFICATION = {
    "test": ("Test", "Prueba"),
    "review": ("Code review", "Revisión de código"),
    "analysis": ("Analysis", "Análisis"),
    "inspection": ("Inspection", "Inspección"),
}

SUMMARY_MARKER = "<!-- requirements-summary -->"
TABLE_MARKER = "<!-- requirements-table -->"
GAPS_MARKER = "<!-- requirements-gaps -->"
MARKERS = (SUMMARY_MARKER, TABLE_MARKER, GAPS_MARKER)


class SecurityRequirementsFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the security-requirements doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("system", "Sistema", "System", None),
        ("target_level", "Nivel objetivo ASVS", "ASVS target level", None),
        ("asvs_version", "Versión de ASVS", "ASVS version", None),
        ("version", "Versión", "Version", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    system: Optional[str] = Field(None, description="The application the requirements apply to")
    target_level: Optional[Literal[1, 2, 3]] = Field(None, description="ASVS level the application must meet")
    asvs_version: str = Field("5.0.0", description="ASVS version the ids refer to")
    version: Optional[str] = Field(None, description="Version of the document")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Security architect or product owner")

    @field_validator("system", "version", "asvs_version", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)


def _status(row: Dict[str, Any]) -> Optional[str]:
    return normalize(row.get("status"), STATUSES, STATUS_ALIASES)


def _level(row: Dict[str, Any]) -> Optional[int]:
    value = t.decimal(row.get("level"))
    return int(value) if value in (1.0, 2.0, 3.0) else None


def _chapter(row: Dict[str, Any]) -> str:
    match = ASVS_ID.match(t.text(row.get("asvs")))
    return f"V{match.group(1)}" if match else "—"


def build_summary(rows: Sequence[Dict[str, Any]], language: str) -> str:
    chapters: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        chapters.setdefault(_chapter(row), []).append(row)

    def order(name: str) -> Tuple[int, str]:
        return (int(name[1:]), name) if name[1:].isdigit() else (999, name)

    body = []
    for chapter in sorted(chapters, key=order):
        members = chapters[chapter]
        body.append([chapter, str(len(members)), *(str(sum(1 for r in members if _status(r) == s)) for s in STATUSES)])
    headers = [t.pick(language, "ASVS chapter", "Capítulo ASVS"), t.pick(language, "Requirements", "Requisitos"),
               *(label(STATUSES, s, s, language) for s in STATUSES)]
    return t.table(headers, body, t.pick(language, "Requirements by ASVS chapter", "Requisitos por capítulo de ASVS"),
                   "tbl-requirements-summary", aligns=["left"] + ["right"] * 5)


def build_table(rows: Sequence[Dict[str, Any]], language: str) -> str:
    body = [
        [
            t.text(r.get("id")), t.text(r.get("asvs")), t.text(r.get("requirement")), t.text(r.get("level")),
            label(STATUSES, _status(r), r.get("status"), language),
            label(VERIFICATION, normalize(r.get("verification"), VERIFICATION), r.get("verification"), language),
            t.text(r.get("evidence")),
        ]
        for r in rows
    ]
    headers = (
        ["ID", "ASVS", "Requisito", "Nivel", "Estado", "Verificación", "Evidencia"] if t.spanish(language)
        else ["ID", "ASVS", "Requirement", "Level", "Status", "Verification", "Evidence"]
    )
    return t.table(headers, body, t.pick(language, "Security requirements", "Requisitos de seguridad"), "tbl-requirements")


def build_gaps(rows: Sequence[Dict[str, Any]], target: Optional[int], language: str) -> str:
    gaps = [r for r in rows if _status(r) in ("partial", "not-met") and (target is None or (_level(r) or 1) <= target)]
    if not gaps:
        return t.note(language, "No gaps at the target level.", "No hay brechas en el nivel objetivo.")
    body = [[t.text(r.get("id")), t.text(r.get("asvs")), t.text(r.get("requirement")),
             label(STATUSES, _status(r), r.get("status"), language), t.text(r.get("owner"))] for r in gaps]
    headers = (
        ["ID", "ASVS", "Requisito", "Estado", "Responsable"] if t.spanish(language)
        else ["ID", "ASVS", "Requirement", "Status", "Owner"]
    )
    return t.table(headers, body, t.pick(language, "Gaps at the target level", "Brechas en el nivel objetivo"), "tbl-requirements-gaps")


def expand_security_requirements(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    """Replace the requirement markers with the summary, the table and the gaps."""
    target = getattr(frontmatter, "target_level", None)

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        rows = loaded.get("requirements") or []
        if not rows:
            empty = t.note(
                language,
                "No requirements declared: add `data.requirements` with id, asvs, requirement, level and status.",
                "No se han declarado requisitos: añade `data.requirements` con id, asvs, requirement, level y status.",
            )
            return {marker: empty for marker in MARKERS}
        return {
            SUMMARY_MARKER: build_summary(rows, language),
            TABLE_MARKER: build_table(rows, language),
            GAPS_MARKER: build_gaps(rows, target, language),
        }

    return t.expand_markers(
        markdown=markdown, frontmatter=frontmatter, draft_path=draft_path, root=root,
        doc_type="security-requirements", markers=MARKERS, build=build, sources=("requirements",),
    )


def check_security_requirements(ir: Any, root: Optional[Path], report: Any) -> None:
    """ASVS ids and levels, a status for every requirement at the target level, evidence and owners."""
    say = t.Reporter(report)
    rows = load(ir, root, say, "requirements", "requirement")
    if rows is None:
        return
    if not rows:
        say.warning("requirement_rows_missing", "No requirements declared; add data.requirements")
        return
    ids_report(say, rows, "requirement", "requirement")
    target = getattr(ir.frontmatter, "target_level", None)
    for row in rows:
        identifier = t.text(row.get("id")) or "?"
        if not ASVS_ID.match(t.text(row.get("asvs"))):
            say.error("requirement_asvs_invalid", f"Requirement {identifier} has asvs '{t.text(row.get('asvs'))}'; use an id such as V6.2.1")
        level = _level(row)
        if level is None:
            say.error("requirement_level_invalid", f"Requirement {identifier} has level '{t.text(row.get('level'))}'; use 1, 2 or 3")
        if not t.text(row.get("requirement")):
            say.error("requirement_text_missing", f"Requirement {identifier} has no text")
        status = _status(row)
        in_scope = target is None or level is None or level <= target
        if status is None:
            if t.text(row.get("status")):
                say.error("requirement_status_invalid", f"Requirement {identifier} has status '{t.text(row.get('status'))}'; use {choices(STATUSES)}")
            elif in_scope:
                say.warning("requirement_status_missing", f"Requirement {identifier} is at or below the target level but has no status")
        if t.text(row.get("verification")) and normalize(row.get("verification"), VERIFICATION) is None:
            say.error("requirement_verification_invalid", f"Requirement {identifier} has verification '{t.text(row.get('verification'))}'; use {choices(VERIFICATION)}")
        if status == "met" and not t.text(row.get("evidence")):
            say.warning("requirement_evidence_missing", f"Requirement {identifier} is met but names no evidence")
        if status == "not-applicable" and not t.text(row.get("evidence")):
            say.warning("requirement_na_unjustified", f"Requirement {identifier} is not applicable; say why in evidence")
        if status in ("partial", "not-met") and in_scope and not t.text(row.get("owner")):
            say.warning("requirement_gap_unowned", f"Requirement {identifier} is a gap at the target level with no owner")
