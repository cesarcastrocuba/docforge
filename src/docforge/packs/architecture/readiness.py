"""Production readiness review, doc type ``readiness``.

The checklist uses the six pillars of the AWS Well-Architected Framework as its
structure, inside the production readiness review (PRR) that Google SRE runs
before a launch. The per-pillar summary and the open-items table are computed
from ``data.checklist``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge import data as data_binding
from docforge.data import load_data
from docforge.models.document import ValidationIssue
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

PILLARS = (
    "operational-excellence",
    "security",
    "reliability",
    "performance-efficiency",
    "cost-optimization",
    "sustainability",
)
PILLAR_LABELS = {
    "operational-excellence": {"en": "Operational excellence", "es": "Excelencia operativa"},
    "security": {"en": "Security", "es": "Seguridad"},
    "reliability": {"en": "Reliability", "es": "Fiabilidad"},
    "performance-efficiency": {
        "en": "Performance efficiency",
        "es": "Eficiencia del rendimiento",
    },
    "cost-optimization": {"en": "Cost optimization", "es": "Optimización de costes"},
    "sustainability": {"en": "Sustainability", "es": "Sostenibilidad"},
}
_PILLAR_ALIASES = {
    alias: name
    for name in PILLARS
    for alias in (
        name,
        name.replace("-", " "),
        name.replace("-", "_"),
        PILLAR_LABELS[name]["en"].lower(),
        PILLAR_LABELS[name]["es"].lower(),
    )
}

CHECKLIST_STATUSES = ("met", "partial", "not-met", "n/a")
STATUS_LABELS = {
    "met": {"en": "Met", "es": "Cumple"},
    "partial": {"en": "Partial", "es": "Parcial"},
    "not-met": {"en": "Not met", "es": "No cumple"},
    "n/a": {"en": "N/A", "es": "N/A"},
}
_STATUS_ALIASES = {
    "met": "met",
    "cumple": "met",
    "partial": "partial",
    "parcial": "partial",
    "not-met": "not-met",
    "not_met": "not-met",
    "not met": "not-met",
    "no cumple": "not-met",
    "n/a": "n/a",
    "na": "n/a",
    "not applicable": "n/a",
    "no aplica": "n/a",
}

RISK_LEVELS = ("high", "medium", "low")
RISK_LABELS = {
    "high": {"en": "High", "es": "Alto"},
    "medium": {"en": "Medium", "es": "Medio"},
    "low": {"en": "Low", "es": "Bajo"},
}
_RISK_RANK = {name: rank for rank, name in enumerate(RISK_LEVELS)}
_STATUS_RANK = {"not-met": 0, "partial": 1}

DECISIONS = ("go", "go-with-conditions", "no-go", "pending")
DECISION_LABELS = {
    "go": {"en": "Go", "es": "Adelante"},
    "go-with-conditions": {"en": "Go with conditions", "es": "Adelante con condiciones"},
    "no-go": {"en": "No go", "es": "No adelante"},
    "pending": {"en": "Pending", "es": "Pendiente"},
}
_DECISION_ALIASES = {
    "go": "go",
    "adelante": "go",
    "go-with-conditions": "go-with-conditions",
    "go with conditions": "go-with-conditions",
    "adelante con condiciones": "go-with-conditions",
    "no-go": "no-go",
    "no go": "no-go",
    "no adelante": "no-go",
    "pending": "pending",
    "pendiente": "pending",
}

SUMMARY_MARKER = "<!-- readiness-summary -->"
OPEN_ITEMS_MARKER = "<!-- readiness-open-items -->"
SUMMARY_TABLE_ID = "tbl-readiness-summary"
OPEN_ITEMS_TABLE_ID = "tbl-readiness-open-items"


class ReadinessFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the readiness doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("service", "Servicio", "Service", None),
        ("review_date", "Fecha de revisión", "Review date", None),
        ("launch_date", "Fecha de lanzamiento", "Launch date", None),
        ("decision_display", "Decisión", "Decision", None),
        ("reviewers", "Revisores", "Reviewers", None),
    )

    model_config = ConfigDict(extra="forbid")

    service: Optional[str] = Field(None, description="Service or system reviewed")
    review_date: Optional[str] = Field(None, description="Review date (YYYY-MM-DD)")
    launch_date: Optional[str] = Field(None, description="Planned launch date (YYYY-MM-DD)")
    reviewers: List[str] = Field(default_factory=list, description="Review panel members")
    decision: str = Field("pending", description="go, go-with-conditions, no-go or pending")

    @field_validator("review_date", "launch_date", mode="before")
    @classmethod
    def _iso_date(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        return value.isoformat() if hasattr(value, "isoformat") else str(value)

    @field_validator("reviewers", mode="before")
    @classmethod
    def _one_reviewer(cls, value: Any) -> Any:
        if value is None:
            return []
        if isinstance(value, str):
            return [value] if value.strip() else []
        return value

    @field_validator("decision", mode="before")
    @classmethod
    def _normalize_decision(cls, value: Any) -> str:
        key = re.sub(r"\s+", " ", str(value or "").strip().lower()).replace("_", "-")
        if key in DECISIONS:
            return key
        if key in _DECISION_ALIASES:
            return _DECISION_ALIASES[key]
        raise ValueError(
            f"Invalid decision '{value}'. Must be one of: {', '.join(DECISIONS)}"
        )

    @property
    def decision_display(self) -> str:
        """The decision with its document capitalisation."""
        language = "es" if str(getattr(self, "language", "") or "").lower().startswith("es") else "en"
        return DECISION_LABELS.get(self.decision, {}).get(language, self.decision)


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _spanish(language: Any) -> bool:
    return _text(language).lower().startswith("es")


def normalize_pillar(value: Any) -> Optional[str]:
    """The canonical pillar of a cell, or None when it is not one of the six.

    Case, hyphens or spaces and the British spelling of *optimisation* do not
    matter, and the Spanish names of the pillars are accepted too.
    """
    key = re.sub(r"\s+", " ", _text(value).lower()).replace("_", "-")
    key = key.replace("optimisation", "optimization")
    if key in _PILLAR_ALIASES:
        return _PILLAR_ALIASES[key]
    compact = key.replace("-", " ")
    for alias, name in _PILLAR_ALIASES.items():
        if alias.replace("_", " ").replace("-", " ") == compact:
            return name
    return None


def normalize_status(value: Any) -> Optional[str]:
    key = _text(value).lower().replace("_", "-")
    if key in CHECKLIST_STATUSES:
        return key
    return _STATUS_ALIASES.get(key) or _STATUS_ALIASES.get(key.replace("-", " "))


def normalize_risk(value: Any) -> Optional[str]:
    key = _text(value).lower()
    return key if key in RISK_LEVELS else None


def load_checklist(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> Optional[List[Dict[str, Any]]]:
    """The checklist rows, or None when the draft declares no data file."""
    declarations = getattr(frontmatter, "data", None) or {}
    if not isinstance(declarations, Mapping) or "checklist" not in declarations:
        return None
    if draft_path is None:
        from docforge.data import DataError

        raise DataError("data_missing", "'checklist' needs the draft path")
    rows = load_data(Path(draft_path), frontmatter, root)["checklist"]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        from docforge.data import DataError

        raise DataError("data_type", "data 'checklist' must be a list of rows")
    return rows


def _normalize_key(key: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(key).strip().lower()).strip("_")


def row_value(row: Mapping[str, Any], *names: str) -> str:
    """A cell of a checklist row, accepting ``not-met`` keys as written."""
    normalized = {_normalize_key(key): value for key, value in row.items()}
    for name in names:
        key = _normalize_key(name)
        if key in normalized:
            return _text(normalized[key])
    return ""


def item_id(row: Mapping[str, Any]) -> str:
    return row_value(row, "id", "item", "check")


def item_pillar(row: Mapping[str, Any]) -> str:
    return row_value(row, "pillar")


def item_status(row: Mapping[str, Any]) -> str:
    return normalize_status(row_value(row, "status")) or _text(row_value(row, "status"))


def item_risk(row: Mapping[str, Any]) -> str:
    return row_value(row, "risk").lower()


def _escape(value: Any) -> str:
    return _text(value).replace("|", "\\|").replace("\n", " ")


def _table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    aligns: Sequence[str],
    caption: str,
    caption_id: str,
) -> str:
    separators = {"left": ":---", "right": "---:", "center": ":---:"}
    lines = [
        "| " + " | ".join(_escape(header) for header in headers) + " |",
        "| " + " | ".join(separators[align] for align in aligns) + " |",
    ]
    lines.extend("| " + " | ".join(_escape(cell) for cell in row) + " |" for row in rows)
    lines.append("")
    lines.append(f": {caption} {{#{caption_id}}}")
    return "\n".join(lines)


def _pillar_label(pillar: str, language: str) -> str:
    labels = PILLAR_LABELS.get(pillar)
    if labels is None:
        return pillar
    return labels["es" if _spanish(language) else "en"]


def _status_label(status: str, language: str) -> str:
    labels = STATUS_LABELS.get(status)
    if labels is None:
        return status
    return labels["es" if _spanish(language) else "en"]


def _risk_label(risk: str, language: str) -> str:
    labels = RISK_LABELS.get(risk)
    if labels is None:
        return risk
    return labels["es" if _spanish(language) else "en"]


def summary_table(rows: Sequence[Mapping[str, Any]], language: str = "en") -> str:
    """Items, met, partial, not met and percent met for each of the six pillars.

    Only ``met``, ``partial`` and ``not-met`` rows count: an item that does not
    apply, or one whose status is not recognised, is left out of every column so
    the four numbers of a row always agree. A pillar with no applicable item
    prints an em dash instead of a meaningless 0.0 %.
    """
    spanish = _spanish(language)
    headers = (
        ["Pilar", "Elementos", "Cumple", "Parcial", "No cumple", "% Cumple"]
        if spanish
        else ["Pillar", "Items", "Met", "Partial", "Not met", "% met"]
    )
    counted = ("met", "partial", "not-met")

    def share(met: int, items: int) -> str:
        return data_binding.percent(100.0 * met / items, 1, language) if items else "—"

    body: List[List[str]] = []
    totals = {"items": 0, "met": 0, "partial": 0, "not-met": 0}
    for pillar in PILLARS:
        counts = {"items": 0, "met": 0, "partial": 0, "not-met": 0}
        for row in rows:
            if normalize_pillar(item_pillar(row)) != pillar:
                continue
            status = item_status(row)
            if status not in counted:
                continue
            counts["items"] += 1
            counts[status] += 1
        for key in totals:
            totals[key] += counts[key]
        body.append(
            [
                _pillar_label(pillar, language),
                data_binding.number(counts["items"], 0, language),
                data_binding.number(counts["met"], 0, language),
                data_binding.number(counts["partial"], 0, language),
                data_binding.number(counts["not-met"], 0, language),
                share(counts["met"], counts["items"]),
            ]
        )
    body.append(
        [
            "**Total**",
            f"**{data_binding.number(totals['items'], 0, language)}**",
            f"**{data_binding.number(totals['met'], 0, language)}**",
            f"**{data_binding.number(totals['partial'], 0, language)}**",
            f"**{data_binding.number(totals['not-met'], 0, language)}**",
            f"**{share(totals['met'], totals['items'])}**",
        ]
    )
    return _table(
        headers,
        body,
        ["left", "right", "right", "right", "right", "right"],
        "Resultado por pilar" if spanish else "Results by pillar",
        SUMMARY_TABLE_ID,
    )


def open_items(rows: Sequence[Mapping[str, Any]]) -> List[Mapping[str, Any]]:
    """Partial and not-met items, worst risk first, in file order within a risk."""
    open_rows = [row for row in rows if item_status(row) in _STATUS_RANK]
    return sorted(
        open_rows,
        key=lambda row: _RISK_RANK.get(item_risk(row), len(RISK_LEVELS)),
    )


def open_items_table(rows: Sequence[Mapping[str, Any]], language: str = "en") -> str:
    """The open items with their risk, owner and due date, or a note when none remain."""
    spanish = _spanish(language)
    pending = open_items(rows)
    if not rows:
        return (
            "_No se han declarado elementos de la lista: añade `data.checklist`._"
            if spanish
            else "_No checklist items declared: add `data.checklist`._"
        )
    if not pending:
        return (
            "_No hay puntos abiertos: todos los elementos cumplen o no aplican._"
            if spanish
            else "_No open items: every checklist item is met or does not apply._"
        )
    headers = (
        ["ID", "Pilar", "Pregunta", "Estado", "Riesgo", "Responsable", "Vencimiento"]
        if spanish
        else ["ID", "Pillar", "Question", "Status", "Risk", "Owner", "Due"]
    )
    body = []
    for row in pending:
        pillar = normalize_pillar(item_pillar(row)) or item_pillar(row)
        body.append(
            [
                item_id(row),
                _pillar_label(pillar, language),
                row_value(row, "question"),
                _status_label(item_status(row), language),
                _risk_label(item_risk(row), language) or "—",
                row_value(row, "owner"),
                row_value(row, "due"),
            ]
        )
    return _table(
        headers,
        body,
        ["left", "left", "left", "left", "left", "left", "left"],
        "Puntos abiertos y condiciones" if spanish else "Open items and conditions",
        OPEN_ITEMS_TABLE_ID,
    )


def expand_readiness_tables(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the summary and open-items markers with generated Markdown tables."""
    if getattr(frontmatter, "doc_type", "") != "readiness":
        return markdown
    if SUMMARY_MARKER not in markdown and OPEN_ITEMS_MARKER not in markdown:
        return markdown
    from docforge.data import DataError
    from docforge.packs import PackError

    language = _text(getattr(frontmatter, "language", "")) or "en"
    try:
        rows = load_checklist(frontmatter, draft_path, root)
    except DataError as error:
        raise PackError(str(error)) from error
    if rows:
        summary = summary_table(rows, language)
        items = open_items_table(rows, language)
    else:
        note = (
            "_No se han declarado elementos de la lista: añade `data.checklist` con las "
            "columnas id, pillar, question, status, risk, evidence, owner y due._"
            if _spanish(language)
            else "_No checklist items declared: add `data.checklist` with the columns "
            "id, pillar, question, status, risk, evidence, owner and due._"
        )
        summary = items = note
    return markdown.replace(SUMMARY_MARKER, summary).replace(OPEN_ITEMS_MARKER, items)


def check_readiness(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the decision, the six pillars, ownership and evidence."""
    from docforge.data import DataError

    def add(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    try:
        rows = load_checklist(ir.frontmatter, ir.source_file, root)
    except DataError as error:
        add("error", "readiness_data", str(error))
        return
    if not rows:
        return

    decision = _text(getattr(ir.frontmatter, "decision", "")).lower()
    for row in rows:
        identifier = item_id(row) or "(no id)"
        raw_pillar = item_pillar(row)
        pillar = normalize_pillar(raw_pillar)
        raw_status = row_value(row, "status")
        status = normalize_status(raw_status)
        raw_risk = row_value(row, "risk")
        risk = normalize_risk(raw_risk)

        if pillar is None:
            add(
                "error",
                "readiness_unknown_pillar",
                f"Item {identifier} names pillar '{raw_pillar}'; use one of "
                f"{', '.join(PILLARS)}",
            )
        if status is None:
            where = f"status '{raw_status}'" if raw_status else "no status"
            add(
                "error",
                "readiness_status_invalid",
                f"Item {identifier} has {where}; use one of "
                f"{', '.join(CHECKLIST_STATUSES)}",
            )
        if risk is None and raw_risk:
            add(
                "error",
                "readiness_risk_invalid",
                f"Item {identifier} has risk '{raw_risk}'; use one of "
                f"{', '.join(RISK_LEVELS)}",
            )
        elif risk is None and status in ("partial", "not-met"):
            add(
                "warning",
                "readiness_risk_missing",
                f"Item {identifier} is {status} without a risk; use one of "
                f"{', '.join(RISK_LEVELS)}",
            )

        if decision == "go" and risk == "high" and status == "not-met":
            add(
                "error",
                "readiness_go_with_blockers",
                f"Decision is 'go' but high-risk item {identifier} is not met",
            )

        if status in ("partial", "not-met"):
            missing = [
                label
                for label, value in (
                    ("owner", row_value(row, "owner")),
                    ("due date", row_value(row, "due")),
                )
                if not value
            ]
            if missing:
                add(
                    "warning",
                    "readiness_condition_without_owner",
                    f"Item {identifier} is {status} without {', '.join(missing)}",
                )

        if status == "met" and not row_value(row, "evidence"):
            add(
                "warning",
                "readiness_met_without_evidence",
                f"Item {identifier} is met without evidence",
            )


__all__ = [
    "CHECKLIST_STATUSES",
    "DECISIONS",
    "PILLARS",
    "RISK_LEVELS",
    "ReadinessFields",
    "check_readiness",
    "expand_readiness_tables",
    "load_checklist",
    "normalize_pillar",
    "normalize_risk",
    "normalize_status",
    "open_items",
    "open_items_table",
    "row_value",
    "summary_table",
]
