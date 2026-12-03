"""Business capability maps: fields, generated content and checks.

The document type follows business capability modelling as described by the
BIZBOK Guide and TOGAF (levels L1 to L3), with the ArchiMate nesting of a parent
capability and its children. A heat value from 1 to 5 colours every capability;
the scale is CMMI maturity, strategic importance or investment.

Rows live in the data file declared as ``data.capabilities``. The preprocessor
turns ``<!-- capability-map -->`` into a ``capability-map`` diagram and
``<!-- capability-definitions -->`` into the definitions table and a small
per-level summary.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Literal, Optional, Sequence, Tuple

import yaml
from pydantic import BaseModel, ConfigDict, Field

from docforge.data import load_data, number
from docforge.diagrams.capability import CapabilityDiagram
from docforge.diagrams.model import DiagramError, find_diagram_blocks, parse_diagram
from docforge.models.document import ValidationIssue
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

HEAT_SCALES = ("maturity", "importance", "investment")
CAPABILITY_MAP_MARKER = "<!-- capability-map -->"
CAPABILITY_DEFINITIONS_MARKER = "<!-- capability-definitions -->"

TABLE_HEADERS = {
    "en": (
        "Level",
        "ID",
        "Capability",
        "Parent",
        "Heat",
        "Owner",
        "Applications",
    ),
    "es": (
        "Nivel",
        "ID",
        "Capacidad",
        "Capacidad superior",
        "Calor",
        "Responsable",
        "Aplicaciones",
    ),
}

SUMMARY_HEADERS = {
    "en": ("Level", "Capabilities", "Average heat"),
    "es": ("Nivel", "Capacidades", "Calor medio"),
}


class CapabilityMapFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the capability-map doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("scope", "Alcance", "Scope", None),
        ("heat", "Mapa de calor", "Heat map", None),
    )

    model_config = ConfigDict(extra="forbid")

    scope: Optional[str] = Field(None, description="Business scope the map covers")
    heat: Literal["maturity", "importance", "investment"] = Field(
        "maturity", description="What the 1 to 5 heat scale measures"
    )


def _language(frontmatter: Any) -> str:
    return str(getattr(frontmatter, "language", "") or "en").lower()


def _spanish(frontmatter: Any) -> bool:
    return _language(frontmatter).startswith("es")


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _int_value(value: Any) -> Any:
    """An integer when the cell holds one, otherwise the original text."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return value
    return int(number) if number.is_integer() else value


def _applications(value: Any) -> List[str]:
    if value is None or value == "":
        return []
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    return [item.strip() for item in str(value).replace(";", ",").split(",") if item.strip()]


def _rows(raw: Any) -> List[Dict[str, Any]]:
    """Normalise the data rows into the keys a capability map understands."""
    if not isinstance(raw, list):
        return []
    rows: List[Dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        row = {
            "id": _text(item.get("id")),
            "name": _text(item.get("name")),
            "level": _int_value(item.get("level", 1)),
            "parent": _text(item.get("parent")) or None,
            "heat": _int_value(item.get("heat", 3)),
            "owner": _text(item.get("owner")),
            "applications": _applications(item.get("applications")),
        }
        if row["id"]:
            rows.append(row)
    return rows


def capability_rows(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path] = None
) -> List[Dict[str, Any]]:
    """The capabilities declared by ``data.capabilities``, in file order."""
    if draft_path is None:
        return []
    data = load_data(Path(draft_path), frontmatter, root)
    return _rows(data.get("capabilities"))


def _diagram_rows(markdown: str) -> List[Dict[str, Any]]:
    """Rows from a hand-written capability-map diagram, when there is no data."""
    rows: List[Dict[str, Any]] = []
    for block in find_diagram_blocks(markdown):
        try:
            diagram = parse_diagram(block.source)
        except DiagramError:
            continue
        if not isinstance(diagram, CapabilityDiagram):
            continue
        for item in diagram.capabilities:
            rows.append(
                {
                    "id": item.id,
                    "name": item.name,
                    "level": item.level,
                    "parent": item.parent,
                    "heat": item.heat,
                    "owner": item.owner or "",
                    "applications": list(item.applications),
                }
            )
    return rows


def _diagram_yaml(frontmatter: Any, rows: Sequence[Dict[str, Any]]) -> str:
    scope = _text(getattr(frontmatter, "scope", ""))
    scale = _text(getattr(frontmatter, "heat", "maturity")) or "maturity"
    payload: Dict[str, Any] = {
        "type": "capability-map",
        "id": "fig-capability-map",
        "title": scope or "Capability map",
        "heat_scale": scale,
        "legend": "auto",
        "capabilities": [],
    }
    for row in rows:
        entry: Dict[str, Any] = {
            "id": row["id"],
            "name": row["name"] or row["id"],
            "level": row["level"],
            "heat": row["heat"],
        }
        if row["parent"]:
            entry["parent"] = row["parent"]
        payload["capabilities"].append(entry)
    body = yaml.safe_dump(
        payload,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=1000,
    ).rstrip()
    return f"```diagram\n{body}\n```"


def _number(value: Any, decimals: int, language: str) -> str:
    """Use the same number formatting as the data-binding filters."""
    try:
        return number(value, decimals, language)
    except Exception:
        return _text(value)


def _cell(value: Any) -> str:
    return _text(value).replace("|", "\\|") or "—"


def _definitions_table(
    rows: Sequence[Dict[str, Any]], frontmatter: Any
) -> str:
    language = _language(frontmatter)
    headers = TABLE_HEADERS["es" if _spanish(frontmatter) else "en"]
    names = {row["id"]: row["name"] for row in rows}
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(":---" for _ in headers) + " |",
    ]
    ordered = [
        row for _, row in sorted(enumerate(rows), key=lambda pair: (_level(pair[1]), pair[0]))
    ]
    for row in ordered:
        parent = _cell(names.get(row["parent"], row["parent"]))
        applications = ", ".join(row["applications"]) or "—"
        lines.append(
            "| "
            + " | ".join(
                (
                    _number(row["level"], 0, language) if _is_int(row["level"]) else _cell(row["level"]),
                    _cell(row["id"]),
                    _cell(row["name"]),
                    parent,
                    _number(row["heat"], 0, language) if _is_int(row["heat"]) else _cell(row["heat"]),
                    _cell(row["owner"]),
                    applications,
                )
            )
            + " |"
        )
    return "\n".join(lines)


def _summary_table(rows: Sequence[Dict[str, Any]], frontmatter: Any) -> str:
    language = _language(frontmatter)
    headers = SUMMARY_HEADERS["es" if _spanish(frontmatter) else "en"]
    levels: Dict[int, Tuple[int, List[int]]] = {}
    for row in rows:
        if not _is_int(row["level"]):
            continue
        level = int(row["level"])
        count, heats = levels.setdefault(level, (0, []))
        heats = list(heats)
        if _is_int(row["heat"]):
            heats.append(int(row["heat"]))
        levels[level] = (count + 1, heats)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| ---: | ---: | ---: |",
    ]
    for level in sorted(levels):
        count, heats = levels[level]
        average = sum(heats) / len(heats) if heats else 0.0
        lines.append(
            f"| {_number(level, 0, language)} | {_number(count, 0, language)} "
            f"| {_number(average, 1, language)} |"
        )
    return "\n".join(lines)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _level(row: Dict[str, Any]) -> int:
    return int(row["level"]) if _is_int(row["level"]) else 99


def expand_capability_map(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Expand the map and definitions markers from ``data.capabilities``."""
    if getattr(frontmatter, "doc_type", "") != "capability-map":
        return markdown
    if (
        CAPABILITY_MAP_MARKER not in markdown
        and CAPABILITY_DEFINITIONS_MARKER not in markdown
    ):
        return markdown
    rows = capability_rows(frontmatter, draft_path, root)
    if not rows:
        return markdown
    if CAPABILITY_MAP_MARKER in markdown:
        markdown = markdown.replace(CAPABILITY_MAP_MARKER, _diagram_yaml(frontmatter, rows))
    if CAPABILITY_DEFINITIONS_MARKER in markdown:
        table = _definitions_table(rows, frontmatter) + "\n\n" + _summary_table(rows, frontmatter)
        markdown = markdown.replace(CAPABILITY_DEFINITIONS_MARKER, table)
    return markdown


def check_capability_map(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the capability hierarchy and its heat values."""
    rows: List[Dict[str, Any]] = []
    try:
        rows = capability_rows(ir.frontmatter, ir.source_file, root)
    except Exception:
        rows = []
    if not rows:
        rows = _diagram_rows(ir.markdown_content)

    known = {row["id"] for row in rows}
    levels = {row["id"]: row["level"] for row in rows}

    def issue(rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level="error", rule=rule, message=message))
        report.is_valid = False

    for row in rows:
        if row["parent"] and row["parent"] not in known:
            issue(
                "capability_parent_unknown",
                f"Capability '{row['id']}' names unknown parent '{row['parent']}'",
            )
        level = row["level"]
        if not _is_int(level) or level not in (1, 2, 3):
            issue(
                "capability_level_invalid",
                f"Capability '{row['id']}' has level {level!r}; levels are 1, 2 and 3",
            )
        elif row["parent"] and row["parent"] in levels:
            parent_level = levels[row["parent"]]
            if not _is_int(parent_level) or level != parent_level + 1:
                issue(
                    "capability_level_invalid",
                    f"Capability '{row['id']}' is level {level} but its parent "
                    f"'{row['parent']}' is level {parent_level}; a child is exactly one "
                    "level below its parent",
                )
        elif not row["parent"] and level != 1:
            issue(
                "capability_level_invalid",
                f"Capability '{row['id']}' is level {level} without a parent; only a "
                "level 1 capability has no parent",
            )
        heat = row["heat"]
        if not _is_int(heat) or not 1 <= heat <= 5:
            issue(
                "capability_heat_range",
                f"Capability '{row['id']}' has heat {heat!r}; the heat scale is 1 to 5",
            )


PREPROCESSORS = [expand_capability_map]
