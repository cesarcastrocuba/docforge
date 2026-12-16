"""Control matrix, doc type ``control-matrix``.

The controls an organisation applies and how far each is implemented, as the Statement of
Applicability of ISO/IEC 27001:2022 (clause 6.1.3 d) records them: every necessary control, why
it is included, whether it is implemented, and why any Annex A control is excluded. Each control
may also name the NIST Cybersecurity Framework 2.0 subcategories it serves (such as
``PR.AA-01``), so one matrix answers both. The document carries only the identifiers and the
names the author writes, never the text of either standard.

``data.controls`` holds ``id`` (``A.5.1`` to ``A.8.34`` with ``framework: iso27001-2022``),
``name``, ``applicable`` (yes or no), ``justification``, ``implementation`` (``implemented``,
``partial``, ``planned`` or ``not-implemented``), ``owner``, ``evidence``, ``csf`` and
``risks``. The markers ``<!-- control-summary -->``, ``<!-- control-matrix -->``,
``<!-- control-exclusions -->`` and ``<!-- control-coverage -->`` (a DiagramForge
``coverage-matrix``: one column per Annex A theme, the count of controls in each state) become tables and a diagram.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Literal, Optional, Sequence, Tuple

import yaml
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

# Annex A of ISO/IEC 27001:2022: four themes and the number of controls in each (93 in all).
THEMES = {
    "5": (("Organizational", "Organizativos"), 37),
    "6": (("People", "Personas"), 8),
    "7": (("Physical", "Físicos"), 14),
    "8": (("Technological", "Tecnológicos"), 34),
}
ANNEX_A_TOTAL = sum(count for _, count in THEMES.values())
ANNEX_A_ID = re.compile(r"^A\.(\d)\.(\d{1,2})$")
CSF_ID = re.compile(r"^(GV|ID|PR|DE|RS|RC)\.[A-Z]{2}-\d{2}$")
IMPLEMENTATION = {
    "implemented": ("Implemented", "Implantado"),
    "partial": ("Partially implemented", "Implantado en parte"),
    "planned": ("Planned", "Planificado"),
    "not-implemented": ("Not implemented", "No implantado"),
}
IMPLEMENTATION_ALIASES = {"yes": "implemented", "done": "implemented", "in-progress": "partial", "no": "not-implemented"}

SUMMARY_MARKER = "<!-- control-summary -->"
MATRIX_MARKER = "<!-- control-matrix -->"
EXCLUSIONS_MARKER = "<!-- control-exclusions -->"
COVERAGE_MARKER = "<!-- control-coverage -->"
MARKERS = (SUMMARY_MARKER, MATRIX_MARKER, EXCLUSIONS_MARKER, COVERAGE_MARKER)


class ControlMatrixFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the control-matrix doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("scope", "Alcance", "Scope", None),
        ("framework", "Marco", "Framework", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
        ("review_date", "Próxima revisión", "Next review", None),
    )

    model_config = ConfigDict(extra="forbid")

    scope: Optional[str] = Field(None, description="The scope of the management system the controls serve")
    framework: Literal["iso27001-2022", "other"] = Field(
        "iso27001-2022", description="iso27001-2022 checks Annex A ids; other leaves ids free"
    )
    version: Optional[str] = Field(None, description="Version of the matrix")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Who approves the Statement of Applicability")
    review_date: Optional[str] = Field(None, description="Date of the next review")

    @field_validator("version", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)

    @field_validator("review_date", mode="before")
    @classmethod
    def _date(cls, value: Any) -> Optional[str]:
        return t.date_field(value)


def theme_of(identifier: Any) -> Optional[str]:
    match = ANNEX_A_ID.match(t.text(identifier))
    return match.group(1) if match and match.group(1) in THEMES else None


def _applicable(row: Dict[str, Any]) -> Optional[bool]:
    return t.boolean(row.get("applicable"))


def _implementation(row: Dict[str, Any]) -> Optional[str]:
    return normalize(row.get("implementation"), IMPLEMENTATION, IMPLEMENTATION_ALIASES)


def _theme_label(theme: Optional[str], language: str) -> str:
    if theme is None:
        return t.pick(language, "Other", "Otros")
    (english, spanish_label), _ = THEMES[theme]
    return t.pick(language, english, spanish_label)


def build_summary(rows: Sequence[Dict[str, Any]], language: str) -> str:
    groups: Dict[Optional[str], List[Dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(theme_of(row.get("id")), []).append(row)
    body = []
    for theme in [*THEMES, None]:
        members = groups.get(theme)
        if not members:
            continue
        applicable = [row for row in members if _applicable(row) is not False]
        counts = [sum(1 for row in applicable if _implementation(row) == name) for name in IMPLEMENTATION]
        body.append([_theme_label(theme, language), str(len(members)), str(len(members) - len(applicable)), *map(str, counts)])
    headers = [
        t.pick(language, "Theme", "Tema"), t.pick(language, "Controls", "Controles"),
        t.pick(language, "Excluded", "Excluidos"),
        *(label(IMPLEMENTATION, name, name, language) for name in IMPLEMENTATION),
    ]
    return t.table(
        headers, body, t.pick(language, "Controls by theme and implementation", "Controles por tema e implantación"),
        "tbl-control-summary", aligns=["left"] + ["right"] * 6,
    )


def build_matrix(rows: Sequence[Dict[str, Any]], language: str) -> str:
    yes, no = t.pick(language, "Yes", "Sí"), "No"
    body = [
        [
            t.text(row.get("id")),
            t.text(row.get("name")),
            yes if _applicable(row) is not False else no,
            label(IMPLEMENTATION, _implementation(row), row.get("implementation"), language) if _applicable(row) is not False else "",
            t.text(row.get("owner")),
            ", ".join(t.items(row.get("csf"))),
            t.text(row.get("evidence")),
        ]
        for row in rows
    ]
    headers = (
        ["ID", "Control", "Aplicable", "Implantación", "Responsable", "NIST CSF 2.0", "Evidencia"]
        if t.spanish(language)
        else ["ID", "Control", "Applicable", "Implementation", "Owner", "NIST CSF 2.0", "Evidence"]
    )
    return t.table(headers, body, t.pick(language, "Statement of Applicability", "Declaración de aplicabilidad"), "tbl-control-matrix")


def build_exclusions(rows: Sequence[Dict[str, Any]], language: str) -> str:
    excluded = [row for row in rows if _applicable(row) is False]
    if not excluded:
        return t.note(language, "No control is excluded.", "No se excluye ningún control.")
    body = [[t.text(row.get("id")), t.text(row.get("name")), t.text(row.get("justification"))] for row in excluded]
    headers = ["ID", "Control", t.pick(language, "Justification for exclusion", "Justificación de la exclusión")]
    return t.table(headers, body, t.pick(language, "Excluded controls", "Controles excluidos"), "tbl-control-exclusions")


def coverage_diagram(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """A DiagramForge ``coverage-matrix``: one column per Annex A theme, one cell per state with its count."""
    states = (
        ("implemented", "full"),
        ("partial", "partial"),
        ("planned", "none"),
        ("not-implemented", "none"),
    )
    columns = []
    for theme in [*THEMES, None]:
        members = [row for row in rows if theme_of(row.get("id")) == theme]
        if not members:
            continue
        items = []
        for name, coverage in states:
            count = sum(1 for row in members if _applicable(row) is not False and _implementation(row) == name)
            if count:
                items.append({"label": f"{label(IMPLEMENTATION, name, name, language)}: {count}", "coverage": coverage})
        excluded = sum(1 for row in members if _applicable(row) is False)
        if excluded:
            items.append({"label": f"{t.pick(language, 'Excluded', 'Excluidos')}: {excluded}", "coverage": "not-applicable"})
        columns.append({"id": f"theme-{theme or 'other'}", "label": _theme_label(theme, language), "items": items})
    data = {
        "type": "coverage-matrix",
        "id": "fig-control-coverage",
        "title": t.pick(language, "Control implementation by theme", "Implantación de controles por tema"),
        "alt": t.pick(
            language,
            f"How many of {len(rows)} controls are implemented, partly implemented, planned or excluded, by theme.",
            f"Cuántos de {len(rows)} controles están implantados, en parte, planificados o excluidos, por tema.",
        ),
        "columns": columns,
    }
    return "```diagram\n" + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000) + "```"


def expand_control_matrix(*, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None) -> str:
    """Replace the control-matrix markers with tables and the coverage diagram."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        rows = loaded.get("controls") or []
        if not rows:
            empty = t.note(
                language,
                "No controls declared: add `data.controls` with id, name, applicable and implementation.",
                "No se han declarado controles: añade `data.controls` con id, name, applicable e implementation.",
            )
            return {marker: empty for marker in MARKERS}
        return {
            SUMMARY_MARKER: build_summary(rows, language),
            MATRIX_MARKER: build_matrix(rows, language),
            EXCLUSIONS_MARKER: build_exclusions(rows, language),
            COVERAGE_MARKER: coverage_diagram(rows, language),
        }

    return t.expand_markers(
        markdown=markdown, frontmatter=frontmatter, draft_path=draft_path, root=root,
        doc_type="control-matrix", markers=MARKERS, build=build, sources=("controls",),
    )


def check_control_matrix(ir: Any, root: Optional[Path], report: Any) -> None:
    """The rules of a Statement of Applicability (ISO/IEC 27001:2022, 6.1.3 d)."""
    say = t.Reporter(report)
    rows = load(ir, root, say, "controls", "control")
    if rows is None:
        return
    if not rows:
        say.warning("control_rows_missing", "The matrix declares no controls; add data.controls")
        return
    ids_report(say, rows, "control", "control")
    iso = getattr(ir.frontmatter, "framework", "iso27001-2022") == "iso27001-2022"
    for row in rows:
        identifier = t.text(row.get("id")) or "?"
        if iso:
            match = ANNEX_A_ID.match(identifier)
            theme = THEMES.get(match.group(1)) if match else None
            if match is None or theme is None or not 1 <= int(match.group(2)) <= theme[1]:
                say.error(
                    "control_id_invalid",
                    f"'{identifier}' is not an ISO/IEC 27001:2022 Annex A control (A.5.1-A.5.37, A.6.1-A.6.8, "
                    "A.7.1-A.7.14, A.8.1-A.8.34); set framework: other for other ids",
                )
        if not t.text(row.get("name")):
            say.error("control_name_missing", f"Control {identifier} has no name")
        applicable = _applicable(row)
        if applicable is None:
            say.error("control_applicable_invalid", f"Control {identifier} has applicable '{t.text(row.get('applicable'))}'; use yes or no")
        if applicable is False:
            if not t.text(row.get("justification")):
                say.error("control_exclusion_unjustified", f"Control {identifier} is excluded without a justification (6.1.3 d)")
            continue
        implementation = _implementation(row)
        if implementation is None:
            say.error(
                "control_implementation_invalid",
                f"Control {identifier} has implementation '{t.text(row.get('implementation'))}'; use {choices(IMPLEMENTATION)}",
            )
        if not t.text(row.get("owner")):
            say.warning("control_owner_missing", f"Control {identifier} is applicable but has no owner")
        if implementation in ("implemented", "partial") and not t.text(row.get("evidence")):
            say.warning("control_evidence_missing", f"Control {identifier} is {implementation} but names no evidence")
        if not t.text(row.get("justification")):
            say.warning("control_inclusion_unjustified", f"Control {identifier} gives no reason for its inclusion (6.1.3 d)")
        for subcategory in t.items(row.get("csf")):
            if not CSF_ID.match(subcategory):
                say.error("control_csf_invalid", f"Control {identifier} names '{subcategory}', not a CSF 2.0 subcategory such as PR.AA-01")
    if iso:
        listed = {t.text(row.get("id")) for row in rows if theme_of(row.get("id"))}
        if len(listed) < ANNEX_A_TOTAL:
            say.warning(
                "control_annex_incomplete",
                f"The matrix lists {len(listed)} of the {ANNEX_A_TOTAL} Annex A controls; a Statement of Applicability "
                "says for every Annex A control whether it is included or excluded",
            )
