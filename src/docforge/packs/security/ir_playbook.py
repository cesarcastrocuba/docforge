"""Incident response playbook, doc type ``ir-playbook``.

A playbook says, for one kind of incident, who does what and in which order. It follows the
incident response life cycle of NIST SP 800-61 Rev. 3 (2025), which places response inside the
Respond and Recover functions of the NIST Cybersecurity Framework 2.0 and keeps improvement as a
separate activity, and the planning guidance of ISO/IEC 27035-2:2023. The steps live in
``data.steps``: ``id``, ``phase`` (``detect``, ``analyse``, ``contain``, ``eradicate``,
``recover``, ``communicate`` or ``learn``), ``action``, ``owner`` and, when they apply,
``decision`` (the criterion of a decision point), ``evidence`` (what to preserve) and ``time``
(the target time, such as ``15 min``). ``<!-- playbook-steps -->`` becomes the steps grouped by
phase and ``<!-- playbook-owners -->`` the steps each owner carries.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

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

PHASES = {
    "detect": ("Detect", "Detección"),
    "analyse": ("Analyse", "Análisis"),
    "contain": ("Contain", "Contención"),
    "eradicate": ("Eradicate", "Erradicación"),
    "recover": ("Recover", "Recuperación"),
    "communicate": ("Communicate", "Comunicación"),
    "learn": ("Learn", "Aprendizaje"),
}
PHASE_ALIASES = {
    "detection": "detect",
    "analyze": "analyse",
    "analysis": "analyse",
    "triage": "analyse",
    "containment": "contain",
    "eradication": "eradicate",
    "recovery": "recover",
    "communication": "communicate",
    "notify": "communicate",
    "lessons-learned": "learn",
    "post-incident": "learn",
    "improve": "learn",
}

STEPS_MARKER = "<!-- playbook-steps -->"
OWNERS_MARKER = "<!-- playbook-owners -->"
MARKERS = (STEPS_MARKER, OWNERS_MARKER)


class IrPlaybookFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the ir-playbook doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("playbook_id", "Identificador", "Playbook", None),
        ("scenario", "Escenario", "Scenario", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
        ("review_date", "Próxima revisión", "Next review", None),
    )

    model_config = ConfigDict(extra="forbid")

    playbook_id: Optional[str] = Field(None, description="Identifier, such as PB-07")
    scenario: Optional[str] = Field(None, description="The kind of incident the playbook handles")
    version: Optional[str] = Field(None, description="Version of the playbook")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Who keeps the playbook current")
    review_date: Optional[str] = Field(None, description="Date of the next review")

    @field_validator("playbook_id", "scenario", "version", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)

    @field_validator("review_date", mode="before")
    @classmethod
    def _date(cls, value: Any) -> Optional[str]:
        return t.date_field(value)


def _phase(row: Dict[str, Any]) -> Optional[str]:
    return normalize(row.get("phase"), PHASES, PHASE_ALIASES)


def build_steps(rows: Sequence[Dict[str, Any]], language: str) -> str:
    order = {name: index for index, name in enumerate(PHASES)}
    ordered = sorted(enumerate(rows), key=lambda pair: (order.get(_phase(pair[1]) or "", len(order)), pair[0]))
    body = [
        [
            label(PHASES, _phase(row), row.get("phase"), language),
            t.text(row.get("id")),
            t.text(row.get("action")),
            t.text(row.get("owner")),
            t.text(row.get("decision")),
            t.text(row.get("evidence")),
            t.text(row.get("time")),
        ]
        for _, row in ordered
    ]
    headers = (
        ["Fase", "ID", "Acción", "Responsable", "Decisión", "Evidencia", "Tiempo objetivo"]
        if t.spanish(language)
        else ["Phase", "ID", "Action", "Owner", "Decision", "Evidence", "Target time"]
    )
    return t.table(headers, body, t.pick(language, "Response steps by phase", "Pasos de respuesta por fase"), "tbl-playbook-steps")


def build_owners(rows: Sequence[Dict[str, Any]], language: str) -> str:
    owners: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        owners.setdefault(t.text(row.get("owner")) or "—", []).append(row)
    body = []
    for owner, steps in owners.items():
        phases = []
        for row in steps:
            shown = label(PHASES, _phase(row), row.get("phase"), language)
            if shown not in phases:
                phases.append(shown)
        body.append([owner, str(len(steps)), ", ".join(t.text(row.get("id")) for row in steps), ", ".join(phases)])
    headers = (
        ["Responsable", "Pasos", "IDs", "Fases"] if t.spanish(language) else ["Owner", "Steps", "IDs", "Phases"]
    )
    return t.table(
        headers, body, t.pick(language, "Steps by owner", "Pasos por responsable"), "tbl-playbook-owners",
        aligns=["left", "right", "left", "left"],
    )


def expand_ir_playbook(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    """Replace the playbook markers with tables built from ``data.steps``."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        rows = loaded.get("steps") or []
        if not rows:
            empty = t.note(
                language,
                "No steps declared: add `data.steps` with id, phase, action and owner.",
                "No se han declarado pasos: añade `data.steps` con id, phase, action y owner.",
            )
            return {marker: empty for marker in MARKERS}
        return {STEPS_MARKER: build_steps(rows, language), OWNERS_MARKER: build_owners(rows, language)}

    return t.expand_markers(
        markdown=markdown, frontmatter=frontmatter, draft_path=draft_path, root=root,
        doc_type="ir-playbook", markers=MARKERS, build=build, sources=("steps",),
    )


def check_ir_playbook(ir: Any, root: Optional[Path], report: Any) -> None:
    """Every step has a phase, an action and an owner; the playbook contains, recovers and learns."""
    say = t.Reporter(report)
    rows = load(ir, root, say, "steps", "playbook")
    if rows is None:
        return
    if not rows:
        say.warning("playbook_steps_missing", "The playbook declares no steps; add data.steps")
        return
    ids_report(say, rows, "playbook_step", "step")
    seen = set()
    for row in rows:
        identifier = t.text(row.get("id")) or "?"
        phase = _phase(row)
        if phase is None:
            say.error(
                "playbook_phase_invalid",
                f"Step {identifier} has phase '{t.text(row.get('phase'))}'; use {choices(PHASES)}",
            )
        seen.add(phase)
        if not t.text(row.get("action")):
            say.error("playbook_action_missing", f"Step {identifier} has no action")
        if not t.text(row.get("owner")):
            say.error("playbook_owner_missing", f"Step {identifier} has no owner; a step nobody owns is not done")
    for phase, why in (
        ("contain", "how the damage is stopped"),
        ("recover", "how normal service returns"),
        ("learn", "the post-incident review NIST SP 800-61 Rev. 3 and ISO/IEC 27035 ask for"),
        ("communicate", "who is told what, and when"),
    ):
        if phase not in seen:
            say.warning("playbook_phase_missing", f"No step in phase '{phase}': add {why}")
