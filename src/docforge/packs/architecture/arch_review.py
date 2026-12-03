"""Architecture review or assessment, following SEI ATAM and ISO/IEC/IEEE 42010.

The review reports ATAM artefacts: the quality-attribute utility tree, analysed
scenarios, risks and non-risks, sensitivity points, trade-offs and findings.
Quality attributes use the ISO/IEC 25010:2023 vocabulary. The findings table and
the per-severity summary are generated from ``data.findings``; the utility tree
is generated from ``data.utility_tree``, each scenario ranked by its importance
to the business and its difficulty to achieve (H, M or L), as ATAM step 5 asks.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge import data as data_binding
from docforge.data import load_data
from docforge.models.document import ValidationIssue
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

ARCH_REVIEW_METHODS = ("atam", "lightweight", "well-architected")
METHOD_LABELS = {
    "atam": "ATAM",
    "lightweight": "Lightweight",
    "well-architected": "Well-Architected",
}
FINDING_SEVERITIES = ("critical", "high", "medium", "low")
FINDING_STATUSES = ("open", "accepted", "mitigated", "closed")
FINDINGS_MARKER = "<!-- review-findings -->"
SUMMARY_MARKER = "<!-- review-summary -->"
UTILITY_MARKER = "<!-- utility-tree -->"
PRIORITIES = ("H", "M", "L")
_PRIORITY_WORDS = {"h": "H", "high": "H", "m": "M", "medium": "M", "l": "L", "low": "L"}

_SEVERITY_RANK = {name: rank for rank, name in enumerate(FINDING_SEVERITIES)}
_SEVERITY_LABELS = {
    "critical": {"en": "Critical", "es": "Crítica"},
    "high": {"en": "High", "es": "Alta"},
    "medium": {"en": "Medium", "es": "Media"},
    "low": {"en": "Low", "es": "Baja"},
}
_STATUS_LABELS = {
    "open": {"en": "Open", "es": "Abierto"},
    "accepted": {"en": "Accepted", "es": "Aceptado"},
    "mitigated": {"en": "Mitigated", "es": "Mitigado"},
    "closed": {"en": "Closed", "es": "Cerrado"},
}


class ArchReviewFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the arch-review doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("system", "Sistema", "System", None),
        ("method_display", "Método", "Method", None),
        ("scope", "Alcance", "Scope", None),
        ("reviewers", "Revisores", "Reviewers", None),
        ("review_date", "Fecha de revisión", "Review date", None),
    )

    model_config = ConfigDict(extra="forbid")

    system: Optional[str] = Field(None, description="System or architecture under review")
    review_date: Optional[str] = Field(None, description="Review date (YYYY-MM-DD)")
    reviewers: List[str] = Field(default_factory=list, description="Review board members")
    scope: Optional[str] = Field(None, description="What the review covers")
    method: Optional[str] = Field(
        None,
        description="Review method: atam, lightweight or well-architected",
    )

    @field_validator("review_date", mode="before")
    @classmethod
    def _iso_date(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        return value.isoformat() if hasattr(value, "isoformat") else str(value)

    @field_validator("method")
    @classmethod
    def _known_method(cls, value: str) -> str:
        cleaned = str(value or "").strip().lower()
        if cleaned not in ARCH_REVIEW_METHODS:
            valid = ", ".join(ARCH_REVIEW_METHODS)
            raise ValueError(f"Invalid method '{value}'. Must be one of: {valid}")
        return cleaned

    @field_validator("reviewers", mode="before")
    @classmethod
    def _one_reviewer(cls, value: Any) -> Any:
        if value is None:
            return []
        if isinstance(value, str):
            return [value] if value.strip() else []
        return value

    @property
    def method_display(self) -> str:
        """The method's standard name, for covers and long-document templates."""
        return METHOD_LABELS.get(self.method or "", self.method or "")


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _spanish(language: Any) -> bool:
    return _text(language).lower().startswith("es")


def load_findings(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> List[Dict[str, str]]:
    """The review's finding rows from the file named by ``data.findings``."""
    return _load_rows("findings", frontmatter, draft_path, root)


def load_utility_tree(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> List[Dict[str, str]]:
    """The utility tree rows from the file named by ``data.utility_tree``."""
    return _load_rows("utility_tree", frontmatter, draft_path, root)


def priority(value: Any) -> str:
    """``H``, ``M`` or ``L`` from a cell, or ``""`` when it is none of them."""
    return _PRIORITY_WORDS.get(_text(value).lower(), "")


def _load_rows(
    name: str, frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> List[Dict[str, str]]:
    if draft_path is None:
        return []
    draft = Path(draft_path)
    declarations = getattr(frontmatter, "data", None) or {}
    if name not in declarations or not draft.is_file():
        return []
    loaded = load_data(draft, frontmatter, root)
    rows = loaded.get(name) or []
    if not isinstance(rows, list):
        return []
    return [
        {str(key): "" if value is None else str(value).strip() for key, value in row.items()}
        for row in rows
        if isinstance(row, dict)
    ]


def _escape(value: Any) -> str:
    return _text(value).replace("|", "\\|").replace("\n", " ")


def _table(
    headers: Sequence[str], rows: Sequence[Sequence[Any]], aligns: Sequence[str]
) -> str:
    separators = {"left": ":---", "right": "---:", "center": ":---:"}
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(separators[align] for align in aligns) + " |",
    ]
    lines.extend("| " + " | ".join(_escape(cell) for cell in row) + " |" for row in rows)
    return "\n".join(lines)


def _label(labels: Dict[str, Dict[str, str]], value: Any, language: str) -> str:
    key = _text(value).lower()
    if key in labels:
        return labels[key]["es" if _spanish(language) else "en"]
    return _text(value)


def _sorted_findings(rows: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    return sorted(
        rows,
        key=lambda row: (
            _SEVERITY_RANK.get(_text(row.get("severity")).lower(), len(FINDING_SEVERITIES)),
            _text(row.get("id")),
        ),
    )


def findings_table(rows: Sequence[Dict[str, str]], language: str = "en") -> str:
    """The findings table, sorted by severity and then id."""
    spanish = _spanish(language)
    headers = (
        [
            "ID",
            "Título",
            "Gravedad",
            "Atributo de calidad",
            "Estado",
            "Responsable",
            "Vencimiento",
            "Recomendación",
        ]
        if spanish
        else [
            "ID",
            "Title",
            "Severity",
            "Quality attribute",
            "Status",
            "Owner",
            "Due",
            "Recommendation",
        ]
    )
    body = [
        [
            _text(row.get("id")),
            _text(row.get("title")),
            _label(_SEVERITY_LABELS, row.get("severity"), language),
            _text(row.get("quality_attribute")),
            _label(_STATUS_LABELS, row.get("status"), language),
            _text(row.get("owner")),
            _text(row.get("due")),
            _text(row.get("recommendation")),
        ]
        for row in _sorted_findings(rows)
    ]
    return _table(headers, body, ["left", "left", "left", "left", "left", "left", "left", "left"])


def summary_table(rows: Sequence[Dict[str, str]], language: str = "en") -> str:
    """Finding counts per severity and status, with each severity's share."""
    spanish = _spanish(language)
    headers = (
        ["Gravedad", "Abierto", "Aceptado", "Mitigado", "Cerrado", "Total", "Cuota"]
        if spanish
        else ["Severity", "Open", "Accepted", "Mitigated", "Closed", "Total", "Share"]
    )
    total_rows = len(rows)
    body: List[List[str]] = []
    for severity in FINDING_SEVERITIES:
        subset = [row for row in rows if _text(row.get("severity")).lower() == severity]
        counts = [
            sum(1 for row in subset if _text(row.get("status")).lower() == status)
            for status in FINDING_STATUSES
        ]
        share = (
            data_binding.percent(100.0 * len(subset) / total_rows, 1, language)
            if total_rows
            else data_binding.percent(0, 1, language)
        )
        body.append(
            [
                _label(_SEVERITY_LABELS, severity, language),
                *(data_binding.number(count, 0, language) for count in counts),
                data_binding.number(len(subset), 0, language),
                share,
            ]
        )
    totals = [
        sum(1 for row in rows if _text(row.get("status")).lower() == status)
        for status in FINDING_STATUSES
    ]
    body.append(
        [
            "**Total**",
            *(f"**{data_binding.number(count, 0, language)}**" for count in totals),
            f"**{data_binding.number(total_rows, 0, language)}**",
            f"**{data_binding.percent(100 if total_rows else 0, 1, language)}**",
        ]
    )
    return _table(headers, body, ["left", "right", "right", "right", "right", "right", "right"])


def utility_tree_table(rows: Sequence[Dict[str, str]], language: str = "en") -> str:
    """The utility tree: attribute, refinement and scenario, with its ranking.

    Attributes and refinements keep the order of the data file; inside a
    refinement the scenarios run from (H, H) to (L, L). A repeated attribute or
    refinement cell is left blank, so the table reads as the tree.
    """
    spanish = _spanish(language)
    headers = (
        ["Atributo de calidad", "Refinamiento", "ID", "Escenario", "Importancia", "Dificultad"]
        if spanish
        else ["Quality attribute", "Refinement", "ID", "Scenario", "Importance", "Difficulty"]
    )
    rank = {value: index for index, value in enumerate(PRIORITIES)}
    attributes: List[str] = []
    refinements: List[Tuple[str, str]] = []
    for row in rows:
        attribute = _text(row.get("attribute"))
        if attribute not in attributes:
            attributes.append(attribute)
        key = (attribute, _text(row.get("refinement")))
        if key not in refinements:
            refinements.append(key)
    ordered = sorted(
        rows,
        key=lambda row: (
            attributes.index(_text(row.get("attribute"))),
            refinements.index((_text(row.get("attribute")), _text(row.get("refinement")))),
            rank.get(priority(row.get("importance")), len(PRIORITIES)),
            rank.get(priority(row.get("difficulty")), len(PRIORITIES)),
            _text(row.get("id")),
        ),
    )
    body = []
    previous: Tuple[str, str] = ("", "")
    for row in ordered:
        attribute = _text(row.get("attribute"))
        refinement = _text(row.get("refinement"))
        body.append(
            [
                f"**{attribute}**" if attribute != previous[0] else "",
                refinement if (attribute, refinement) != previous else "",
                _text(row.get("id")),
                _text(row.get("scenario")),
                priority(row.get("importance")) or _text(row.get("importance")),
                priority(row.get("difficulty")) or _text(row.get("difficulty")),
            ]
        )
        previous = (attribute, refinement)
    return _table(headers, body, ["left", "left", "left", "left", "center", "center"])


def _caption(language: str, caption_id: str, english: str, spanish_text: str) -> str:
    text = spanish_text if _spanish(language) else english
    return f": {text} {{#{caption_id}}}"


def expand_arch_review_tables(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the findings and summary markers with generated Markdown tables."""
    if getattr(frontmatter, "doc_type", "") != "arch-review":
        return markdown
    if not any(marker in markdown for marker in (FINDINGS_MARKER, SUMMARY_MARKER, UTILITY_MARKER)):
        return markdown

    language = _text(getattr(frontmatter, "language", "")) or "en"
    if UTILITY_MARKER in markdown:
        tree = load_utility_tree(frontmatter, draft_path, root)
        markdown = markdown.replace(
            UTILITY_MARKER,
            utility_tree_table(tree, language)
            + "\n"
            + _caption(
                language,
                "tbl-review-utility-tree",
                "Quality attribute utility tree",
                "Árbol de utilidad de atributos de calidad",
            )
            if tree
            else (
                "_No hay árbol de utilidad registrado._"
                if _spanish(language)
                else "_No utility tree recorded._"
            ),
        )
    rows = load_findings(frontmatter, draft_path, root)
    if rows:
        findings = findings_table(rows, language) + "\n" + _caption(
            language, "tbl-review-findings", "Architecture review findings", "Hallazgos de la revisión"
        )
        summary = summary_table(rows, language) + "\n" + _caption(
            language,
            "tbl-review-summary",
            "Findings by severity and status",
            "Hallazgos por gravedad y estado",
        )
    else:
        note = (
            "_No hay hallazgos registrados._"
            if _spanish(language)
            else "_No findings recorded._"
        )
        findings = summary = note
    return markdown.replace(FINDINGS_MARKER, findings).replace(SUMMARY_MARKER, summary)


def check_arch_review(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate arch-review findings: completeness, ownership and allowed values."""
    rows = load_findings(ir.frontmatter, ir.source_file, root)

    def add(level: str, rule: str, message: str) -> None:
        report.issues.append(
            ValidationIssue(level=level, rule=rule, message=message)
        )
        if level == "error":
            report.is_valid = False

    _check_utility_tree(ir, root, rows, add)

    for row in rows:
        finding_id = _text(row.get("id")) or "(no id)"
        severity = _text(row.get("severity")).lower()
        status = _text(row.get("status")).lower()
        recommendation = _text(row.get("recommendation"))
        owner = _text(row.get("owner"))
        due = _text(row.get("due"))

        if not severity or not recommendation:
            missing = [
                label
                for label, value in (("severity", severity), ("recommendation", recommendation))
                if not value
            ]
            add(
                "error",
                "review_finding_incomplete",
                f"Finding {finding_id} is missing {', '.join(missing)}",
            )

        if severity and severity not in FINDING_SEVERITIES:
            add(
                "error",
                "review_severity_invalid",
                f"Finding {finding_id} has invalid severity '{severity}'; "
                f"use {', '.join(FINDING_SEVERITIES)}",
            )
        if status and status not in FINDING_STATUSES:
            add(
                "error",
                "review_severity_invalid",
                f"Finding {finding_id} has invalid status '{status}'; "
                f"use {', '.join(FINDING_STATUSES)}",
            )

        if severity in ("critical", "high") and (not owner or not due):
            missing = [
                label for label, value in (("owner", owner), ("due date", due)) if not value
            ]
            add(
                "warning",
                "review_finding_unowned",
                f"{severity.capitalize()} finding {finding_id} has no {', '.join(missing)}",
            )


def _check_utility_tree(ir: Any, root: Optional[Path], findings, add) -> None:
    """ATAM step 5: every scenario is complete and ranked; findings cite real ones."""
    frontmatter = ir.frontmatter
    tree = load_utility_tree(frontmatter, ir.source_file, root)
    declared = "utility_tree" in (getattr(frontmatter, "data", None) or {})
    if getattr(frontmatter, "method", None) == "atam" and not declared:
        add(
            "warning",
            "review_utility_tree_missing",
            "An ATAM review ranks its scenarios in a utility tree; declare "
            "data.utility_tree and place <!-- utility-tree --> in its section",
        )
    seen: Dict[str, int] = {}
    for row in tree:
        scenario_id = _text(row.get("id")) or "(no id)"
        seen[scenario_id] = seen.get(scenario_id, 0) + 1
        missing = [
            name for name in ("id", "attribute", "refinement", "scenario") if not _text(row.get(name))
        ]
        if missing:
            add(
                "error",
                "review_utility_incomplete",
                f"Utility tree scenario {scenario_id} is missing {', '.join(missing)}",
            )
        for name in ("importance", "difficulty"):
            if not priority(row.get(name)):
                add(
                    "error",
                    "review_utility_priority_invalid",
                    f"Utility tree scenario {scenario_id} has {name} "
                    f"'{_text(row.get(name))}'; use H, M or L",
                )
    for scenario_id, count in seen.items():
        if count > 1:
            add(
                "error",
                "review_utility_incomplete",
                f"Utility tree scenario id {scenario_id} is used {count} times",
            )
    if tree:
        for row in findings:
            cited = _text(row.get("scenario"))
            if cited and cited not in seen:
                add(
                    "warning",
                    "review_scenario_unknown",
                    f"Finding {_text(row.get('id')) or '(no id)'} cites scenario "
                    f"{cited}, which the utility tree does not list",
                )
