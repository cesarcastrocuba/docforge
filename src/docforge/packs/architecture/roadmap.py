"""Architecture roadmap and transition plan, doc type ``roadmap``.

The model follows TOGAF ADM phases E and F (opportunities and solutions,
migration planning): a baseline, a target and the transition architectures
between them, grouped into work packages and ArchiMate-style plateaus. The
generated plan and timeline are computed from the declared work-package data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

ROADMAP_MARKER = "<!-- roadmap-plan -->"
PACKAGES_TABLE_ID = "tbl-roadmap-packages"
TIMELINE_TABLE_ID = "tbl-roadmap-timeline"

_QUARTER = re.compile(r"^\s*(\d{4})\s*-\s*Q([1-4])\s*$", re.IGNORECASE)
_HORIZON = re.compile(
    r"^\s*(\d{4})\s*-\s*Q([1-4])\s*(?:to|a|\.\.|-|–|—)\s*(\d{4})\s*-\s*Q([1-4])\s*$",
    re.IGNORECASE,
)

Quarter = Tuple[int, int]


def quarter(text: Any) -> Quarter:
    """Parse ``YYYY-Qn`` into ``(year, quarter)``; raise ``ValueError`` otherwise."""
    match = _QUARTER.match(str(text or ""))
    if match is None:
        raise ValueError(f"'{text}' is not a quarter in the form YYYY-Qn")
    return int(match.group(1)), int(match.group(2))


def quarter_label(value: Quarter) -> str:
    return f"{value[0]}-Q{value[1]}"


def _display_quarter(value: Quarter) -> str:
    """A quarter label that never wraps in a table cell (a no-break space for the dash)."""
    return f"{value[0]}\u00a0Q{value[1]}"


def _next_quarter(value: Quarter) -> Quarter:
    year, number = value
    return (year + 1, 1) if number == 4 else (year, number + 1)


def quarters_between(start: Quarter, end: Quarter) -> List[Quarter]:
    """Every quarter from ``start`` to ``end``, both included."""
    result: List[Quarter] = []
    current = start
    while current <= end:
        result.append(current)
        current = _next_quarter(current)
    return result


class RoadmapFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the roadmap doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("baseline", "Arquitectura actual", "Baseline", None),
        ("target", "Arquitectura objetivo", "Target", None),
        ("horizon", "Horizonte", "Horizon", None),
    )

    model_config = ConfigDict(extra="forbid")

    baseline: str = Field(..., description="Short name of the baseline architecture")
    target: str = Field(..., description="Short name of the target architecture")
    horizon: str = Field(..., description="Planning horizon, 'YYYY-Qn to YYYY-Qn'")

    @field_validator("horizon")
    @classmethod
    def _validate_horizon(cls, value: str) -> str:
        match = _HORIZON.match(str(value or ""))
        if match is None:
            raise ValueError("must read 'YYYY-Qn to YYYY-Qn', for example '2026-Q1 to 2027-Q4'")
        start = (int(match.group(1)), int(match.group(2)))
        end = (int(match.group(3)), int(match.group(4)))
        if end < start:
            raise ValueError("the horizon end is before its start")
        return f"{quarter_label(start)} to {quarter_label(end)}"


@dataclass(frozen=True)
class WorkPackage:
    """One migration work package of the roadmap."""

    id: str
    name: str
    plateau: str
    start: Quarter
    end: Quarter
    depends_on: Tuple[str, ...] = ()
    owner: str = ""


def _language(frontmatter: Any) -> str:
    return str(getattr(frontmatter, "language", "") or "en")


def _declared(frontmatter: Any) -> Optional[str]:
    data = getattr(frontmatter, "data", None) or {}
    path = data.get("work_packages") if isinstance(data, Mapping) else None
    return str(path) if path else None


def load_rows(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> Optional[List[Dict[str, Any]]]:
    """The work-package rows, or None when the draft declares no data file."""
    from docforge.data import DataError, load_data

    path = _declared(frontmatter)
    if path is None:
        return None
    if draft_path is None:
        raise DataError("data_missing", "'work_packages' needs the draft path")
    rows = load_data(Path(draft_path), {"work_packages": path}, root)["work_packages"]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", "data 'work_packages' must be a list of rows")
    return rows


def _dependencies(value: Any) -> Tuple[str, ...]:
    if isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    else:
        items = re.split(r"[,;]", str(value or ""))
    return tuple(item.strip() for item in items if item.strip() and item.strip() != "-")


def packages_from_rows(rows: Sequence[Mapping[str, Any]]) -> List[WorkPackage]:
    """Turn raw rows into work packages, refusing malformed dates."""
    from docforge.data import DataError

    packages: List[WorkPackage] = []
    for row in rows:
        identifier = str(row.get("id", "") or "").strip()
        if not identifier:
            raise DataError("data_type", "a work package row has no 'id'")
        try:
            start = quarter(row.get("start", ""))
            end = quarter(row.get("end", ""))
        except ValueError as error:
            raise DataError("data_type", f"work package '{identifier}': {error}") from error
        if end < start:
            raise DataError(
                "data_type",
                f"work package '{identifier}' ends before it starts ({quarter_label(start)} to "
                f"{quarter_label(end)})",
            )
        packages.append(
            WorkPackage(
                id=identifier,
                name=str(row.get("name", "") or "").strip(),
                plateau=str(row.get("plateau", "") or "").strip(),
                start=start,
                end=end,
                depends_on=_dependencies(row.get("depends_on", "")),
                owner=str(row.get("owner", "") or "").strip(),
            )
        )
    return packages


def sorted_packages(packages: Sequence[WorkPackage]) -> List[WorkPackage]:
    return sorted(packages, key=lambda item: (item.start, item.id))


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").strip()


def _table(
    headers: Sequence[str],
    aligns: Sequence[str],
    rows: Sequence[Sequence[str]],
    caption: str,
    caption_id: str,
) -> str:
    separator = {"left": ":---", "right": "---:", "center": ":---:"}
    lines = [
        "| " + " | ".join(_cell(header) for header in headers) + " |",
        "| " + " | ".join(separator[align] for align in aligns) + " |",
    ]
    lines.extend("| " + " | ".join(_cell(cell) for cell in row) + " |" for row in rows)
    lines.append("")
    lines.append(f": {caption} {{#{caption_id}}}")
    return "\n".join(lines)


def build_roadmap_plan(
    *,
    packages: Optional[Sequence[Mapping[str, Any]]],
    horizon: str,
    language: str,
) -> str:
    """The work-package table and the quarter timeline that replace the marker."""
    is_spanish = language.lower().startswith("es")
    if not packages:
        return (
            "_No se han declarado paquetes de trabajo: añade `data.work_packages` con las "
            "columnas id, name, plateau, start, end, depends_on y owner._"
            if is_spanish
            else "_No work packages declared: add `data.work_packages` with the columns "
            "id, name, plateau, start, end, depends_on and owner._"
        )

    ordered = sorted_packages(packages_from_rows(packages))
    package_headers = (
        ["Paquete de trabajo", "Meseta", "Inicio", "Fin", "Depende de", "Responsable"]
        if is_spanish
        else ["Work package", "Plateau", "Start", "End", "Depends on", "Owner"]
    )
    package_rows = [
        [
            f"{item.id} — {item.name}" if item.name else item.id,
            item.plateau or "—",
            _display_quarter(item.start),
            _display_quarter(item.end),
            ", ".join(item.depends_on) or "—",
            item.owner or "—",
        ]
        for item in ordered
    ]

    horizon_start, horizon_end = _horizon_range(horizon)
    timeline_quarters = (
        quarters_between(horizon_start, horizon_end) if horizon_start and horizon_end else []
    )
    timeline_headers = [
        "ID",
        *[_display_quarter(value) for value in timeline_quarters],
    ]
    timeline_rows: List[List[str]] = []
    for item in ordered:
        cells = [item.id]
        for value in timeline_quarters:
            cells.append("■" if item.start <= value <= item.end else "")
        timeline_rows.append(cells)

    packages_table = _table(
        package_headers,
        ["left", "left", "center", "center", "left", "left"],
        package_rows,
        "Paquetes de trabajo, por fecha de inicio" if is_spanish else "Work packages, in start order",
        PACKAGES_TABLE_ID,
    )
    if timeline_quarters:
        timeline_table = _table(
            timeline_headers,
            ["left", *["center"] * len(timeline_quarters)],
            timeline_rows,
            "Cronograma de transición" if is_spanish else "Transition timeline",
            TIMELINE_TABLE_ID,
        )
    else:
        timeline_table = (
            f"_Horizonte '{horizon}' no válido; no se ha dibujado el cronograma._"
            if is_spanish
            else f"_Horizon '{horizon}' is not valid; the timeline is not drawn._"
        )
    return f"{packages_table}\n\n{timeline_table}"


def _horizon_range(horizon: str) -> Tuple[Optional[Quarter], Optional[Quarter]]:
    match = _HORIZON.match(str(horizon or ""))
    if match is None:
        return None, None
    return (
        (int(match.group(1)), int(match.group(2))),
        (int(match.group(3)), int(match.group(4))),
    )


def _cycle(graph: Mapping[str, Sequence[str]]) -> Optional[List[str]]:
    """One dependency cycle as a path that repeats its first node, if there is one."""
    color: Dict[str, int] = {node: 0 for node in graph}
    stack: List[str] = []

    def visit(node: str) -> Optional[List[str]]:
        color[node] = 1
        stack.append(node)
        for dependency in graph.get(node, ()):
            if dependency not in color:
                continue
            if color[dependency] == 1:
                start = stack.index(dependency)
                return [*stack[start:], dependency]
            if color[dependency] == 0:
                found = visit(dependency)
                if found is not None:
                    return found
        stack.pop()
        color[node] = 2
        return None

    for node in graph:
        if color[node] == 0:
            found = visit(node)
            if found is not None:
                return found
    return None


def check_roadmap(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the roadmap rules: dependencies, order and horizon."""
    from docforge.data import DataError
    from docforge.models.document import ValidationIssue

    def issue(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    frontmatter = ir.frontmatter
    horizon_start, horizon_end = _horizon_range(str(getattr(frontmatter, "horizon", "") or ""))

    try:
        rows = load_rows(frontmatter, ir.source_file, root)
        packages = packages_from_rows(rows or [])
    except DataError as error:
        issue("error", "roadmap_data", str(error))
        return
    if not packages:
        return

    by_id: Dict[str, WorkPackage] = {}
    for item in packages:
        if item.id in by_id:
            issue(
                "error",
                "roadmap_duplicate_id",
                f"Work package id '{item.id}' is declared more than once",
            )
            continue
        by_id[item.id] = item

    graph = {item.id: [dep for dep in item.depends_on if dep in by_id] for item in packages}
    for item in packages:
        for dependency in item.depends_on:
            if dependency not in by_id:
                issue(
                    "error",
                    "roadmap_dependency_unknown",
                    f"Work package '{item.id}' depends on unknown package '{dependency}'",
                )
            elif item.start < by_id[dependency].end:
                issue(
                    "error",
                    "roadmap_dependency_order",
                    f"Work package '{item.id}' starts in {quarter_label(item.start)}, before "
                    f"'{dependency}' ends in {quarter_label(by_id[dependency].end)}",
                )

    cycle = _cycle(graph)
    if cycle is not None:
        issue(
            "error",
            "roadmap_dependency_cycle",
            "Work packages form a dependency cycle: " + " → ".join(cycle),
        )

    if horizon_start is not None and horizon_end is not None:
        for item in packages:
            if item.start < horizon_start or item.end > horizon_end:
                issue(
                    "warning",
                    "roadmap_outside_horizon",
                    f"Work package '{item.id}' ({quarter_label(item.start)} to "
                    f"{quarter_label(item.end)}) falls outside the horizon "
                    f"{quarter_label(horizon_start)} to {quarter_label(horizon_end)}",
                )


def expand_roadmap_plan(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace ``<!-- roadmap-plan -->`` with the plan and timeline tables."""
    if getattr(frontmatter, "doc_type", "") != "roadmap" or ROADMAP_MARKER not in markdown:
        return markdown
    from docforge.data import DataError
    from docforge.packs import PackError

    try:
        table = build_roadmap_plan(
            packages=load_rows(frontmatter, draft_path, root),
            horizon=str(getattr(frontmatter, "horizon", "") or ""),
            language=_language(frontmatter),
        )
    except DataError as error:
        raise PackError(str(error)) from error
    return markdown.replace(ROADMAP_MARKER, table)


__all__ = [
    "RoadmapFields",
    "WorkPackage",
    "build_roadmap_plan",
    "check_roadmap",
    "expand_roadmap_plan",
    "load_rows",
    "packages_from_rows",
    "quarter",
    "quarters_between",
    "sorted_packages",
]
