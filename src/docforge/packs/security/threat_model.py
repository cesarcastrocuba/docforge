"""Threat model, following STRIDE per element and the OWASP Threat Modeling process.

Threats are enumerated over the elements of a data-flow diagram. Risk follows
the OWASP Risk Rating Methodology likelihood x impact matrix reduced to the
three levels the model declares (low, medium, high). The threat table and the
3x3 matrix are generated from ``data.threats``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

import yaml
from diagramforge import DiagramError, find_diagram_blocks, parse_diagram
from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.data import load_data
from docforge.models.document import ValidationIssue
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

STRIDE_CATEGORIES = ("S", "T", "R", "I", "D", "E")
THREAT_LEVELS = ("low", "medium", "high")
THREAT_MARKER = "<!-- threat-table -->"
MATRIX_MARKER = "<!-- risk-matrix -->"

_LEVEL_VALUE = {"low": 1, "medium": 2, "high": 3}
_LEVEL_RANK = {"high": 0, "medium": 1, "low": 2}
_LEVEL_LABELS = {
    "low": {"en": "Low", "es": "Bajo"},
    "medium": {"en": "Medium", "es": "Medio"},
    "high": {"en": "High", "es": "Alto"},
}
_STATUS_LABELS = {
    "open": {"en": "Open", "es": "Abierto"},
    "accepted": {"en": "Accepted", "es": "Aceptado"},
    "mitigated": {"en": "Mitigated", "es": "Mitigado"},
    "closed": {"en": "Closed", "es": "Cerrado"},
}
class ThreatModelFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the threat-model doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("system", "Sistema", "System", None),
        ("version", "Versión", "Version", None),
    )

    model_config = ConfigDict(extra="forbid")

    system: Optional[str] = Field(None, description="System being threat modelled")
    version: Optional[str] = Field(None, description="Version of the system or model")

    @field_validator("system", "version", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        return str(value)


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _spanish(language: Any) -> bool:
    return _text(language).lower().startswith("es")


def load_threats(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> List[Dict[str, str]]:
    """The model's threat rows from the file named by ``data.threats``."""
    if draft_path is None:
        return []
    draft = Path(draft_path)
    declarations = getattr(frontmatter, "data", None) or {}
    if "threats" not in declarations or not draft.is_file():
        return []
    loaded = load_data(draft, frontmatter, root)
    rows = loaded.get("threats") or []
    if not isinstance(rows, list):
        return []
    return [
        {str(key): "" if value is None else str(value).strip() for key, value in row.items()}
        for row in rows
        if isinstance(row, dict)
    ]


def risk_level(likelihood: Any, impact: Any) -> Optional[str]:
    """OWASP risk level from a 3-point likelihood x impact product."""
    left = _LEVEL_VALUE.get(_text(likelihood).lower())
    right = _LEVEL_VALUE.get(_text(impact).lower())
    if left is None or right is None:
        return None
    score = left * right
    if score <= 2:
        return "low"
    if score <= 4:
        return "medium"
    return "high"


def _label(labels: Dict[str, Dict[str, str]], value: Any, language: str) -> str:
    key = _text(value).lower()
    if key in labels:
        return labels[key]["es" if _spanish(language) else "en"]
    return _text(value)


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


def _sorted_threats(rows: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    return sorted(
        rows,
        key=lambda row: (
            _LEVEL_RANK.get(risk_level(row.get("likelihood"), row.get("impact")) or "", 3),
            _text(row.get("id")),
        ),
    )


def threat_table(
    rows: Sequence[Dict[str, str]], language: str = "en", labels: Optional[Dict[str, str]] = None
) -> str:
    """The threat table, sorted by computed risk and then id.

    ``labels`` names the elements as the data-flow diagram shows them; without it their ids stand.
    """
    spanish = _spanish(language)
    headers = (
        [
            "ID",
            "Elemento",
            "STRIDE",
            "Amenaza",
            "Probabilidad",
            "Impacto",
            "Riesgo",
            "Mitigación",
            "Estado",
            "Residual",
        ]
        if spanish
        else [
            "ID",
            "Element",
            "STRIDE",
            "Threat",
            "Likelihood",
            "Impact",
            "Risk",
            "Mitigation",
            "Status",
            "Residual",
        ]
    )
    body = []
    for row in _sorted_threats(rows):
        stride = _text(row.get("stride")).upper()
        risk = risk_level(row.get("likelihood"), row.get("impact"))
        body.append(
            [
                _text(row.get("id")),
                (labels or {}).get(_text(row.get("element")), _text(row.get("element"))),
                stride,
                _text(row.get("title")),
                _label(_LEVEL_LABELS, row.get("likelihood"), language),
                _label(_LEVEL_LABELS, row.get("impact"), language),
                _label(_LEVEL_LABELS, risk, language) if risk else "—",
                _text(row.get("mitigation")),
                _label(_STATUS_LABELS, row.get("status"), language),
                _label(_LEVEL_LABELS, row.get("residual"), language),
            ]
        )
    return _table(
        headers,
        body,
        ["left", "left", "left", "left", "left", "left", "left", "left", "left", "left"],
    )


def risk_matrix(rows: Sequence[Dict[str, str]], language: str = "en") -> str:
    """A 3x3 likelihood x impact matrix listing the threat id in each cell."""
    spanish = _spanish(language)
    likelihood_header = "Probabilidad \\ Impacto" if spanish else "Likelihood \\ Impact"
    headers = [
        likelihood_header,
        _label(_LEVEL_LABELS, "low", language),
        _label(_LEVEL_LABELS, "medium", language),
        _label(_LEVEL_LABELS, "high", language),
    ]
    body = []
    for likelihood in THREAT_LEVELS[::-1]:
        cells = []
        for impact in THREAT_LEVELS:
            ids = [
                _text(row.get("id"))
                for row in rows
                if _text(row.get("likelihood")).lower() == likelihood
                and _text(row.get("impact")).lower() == impact
            ]
            cells.append(", ".join(sorted(item for item in ids if item)) or "—")
        body.append([_label(_LEVEL_LABELS, likelihood, language), *cells])
    return _table(headers, body, ["left", "left", "left", "left"])


def _caption(language: str, caption_id: str, english: str, spanish_text: str) -> str:
    text = spanish_text if _spanish(language) else english
    return f": {text} {{#{caption_id}}}"


def expand_threat_model_tables(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the threat and matrix markers with generated Markdown tables."""
    if getattr(frontmatter, "doc_type", "") != "threat-model":
        return markdown
    if THREAT_MARKER not in markdown and MATRIX_MARKER not in markdown:
        return markdown

    language = _text(getattr(frontmatter, "language", "")) or "en"
    rows = load_threats(frontmatter, draft_path, root)
    if rows:
        threats = threat_table(rows, language, _dataflow_labels(markdown)) + "\n" + _caption(
            language, "tbl-threats", "Threats and computed risk", "Amenazas y riesgo calculado"
        )
        matrix = risk_matrix(rows, language) + "\n" + _caption(
            language,
            "tbl-risk-matrix",
            "Likelihood x impact matrix",
            "Matriz de probabilidad e impacto",
        )
    else:
        note = (
            "_No hay amenazas registradas._"
            if _spanish(language)
            else "_No threats recorded._"
        )
        threats = matrix = note
    return markdown.replace(THREAT_MARKER, threats).replace(MATRIX_MARKER, matrix)


def _dataflow_labels(markdown: str) -> Dict[str, str]:
    """Element id to label, over every data-flow diagram of the document."""
    labels: Dict[str, str] = {}
    for block in find_diagram_blocks(markdown):
        try:
            diagram = parse_diagram(block.source)
        except DiagramError:
            continue
        if getattr(diagram, "type", None) == "dataflow":
            for element in getattr(diagram, "elements", None) or []:
                labels[str(element.id)] = str(getattr(element, "label", None) or element.id).replace("|", "/")
    return labels


def _dataflow_element_ids(markdown: str) -> Optional[set[str]]:
    """Element ids of every data-flow diagram, or None when there is no diagram."""
    blocks = find_diagram_blocks(markdown)
    has_dataflow = False
    element_ids: set[str] = set()
    for block in blocks:
        try:
            data = yaml.safe_load(block.source) or {}
        except yaml.YAMLError:
            continue
        if not isinstance(data, dict) or data.get("type") != "dataflow":
            continue
        has_dataflow = True
        try:
            diagram = parse_diagram(block.source)
        except DiagramError:
            continue
        for element in getattr(diagram, "elements", []) or []:
            element_ids.add(str(getattr(element, "id", "")))
    return element_ids if has_dataflow else None


def check_threat_model(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the data-flow diagram, element references, STRIDE and mitigations."""
    content = ir.markdown_content
    rows = load_threats(ir.frontmatter, ir.source_file, root)

    def add(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    element_ids = _dataflow_element_ids(content)
    if element_ids is None:
        add(
            "error",
            "threat_dfd_missing",
            "A threat model needs at least one dataflow diagram block",
        )

    for row in rows:
        threat_id = _text(row.get("id")) or "(no id)"
        element = _text(row.get("element"))
        stride = _text(row.get("stride")).upper()
        mitigation = _text(row.get("mitigation"))

        if stride not in STRIDE_CATEGORIES:
            add(
                "error",
                "threat_stride_invalid",
                f"Threat {threat_id} has invalid STRIDE category '{_text(row.get('stride'))}'; "
                f"use one of {', '.join(STRIDE_CATEGORIES)}",
            )

        if element_ids is not None and element not in element_ids:
            message = (
                f"Threat {threat_id} names no data-flow element"
                if not element
                else f"Threat {threat_id} names '{element}', which no dataflow diagram defines"
            )
            add("error", "threat_element_unknown", message)

        if risk_level(row.get("likelihood"), row.get("impact")) == "high" and not mitigation:
            add(
                "warning",
                "threat_unmitigated",
                f"Threat {threat_id} is a high risk without a mitigation",
            )
