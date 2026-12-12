"""Migration plan, doc type ``migration-plan``.

The model follows the AWS seven migration strategies (the "7 Rs") for how each
workload moves, and TOGAF ADM phase F (migration planning) for the waves and for
the implementation and migration plan itself. The workload inventory, the wave
schedule and the strategy summary are generated from ``data.workloads``, so the
draft never carries a hand-copied count.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from docforge.data import number as format_number
from docforge.data import percent as format_percent
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

INVENTORY_MARKER = "<!-- migration-inventory -->"
WAVES_MARKER = "<!-- migration-waves -->"
STRATEGY_MARKER = "<!-- migration-strategy-summary -->"

INVENTORY_TABLE_ID = "tbl-migration-inventory"
WAVES_TABLE_ID = "tbl-migration-waves"
STRATEGY_TABLE_ID = "tbl-migration-strategies"

# The AWS 7 Rs, in the order AWS presents them (retire first, refactor last).
MIGRATION_STRATEGIES = (
    "retire",
    "retain",
    "rehost",
    "relocate",
    "repurchase",
    "replatform",
    "refactor",
)
STRATEGY_LABELS = {
    "retire": "Retire",
    "retain": "Retain",
    "rehost": "Rehost",
    "relocate": "Relocate",
    "repurchase": "Repurchase",
    "replatform": "Replatform",
    "refactor": "Refactor",
}
# Accept the ways teams write the same strategy, without inventing a new one.
STRATEGY_ALIASES = {
    "re-host": "rehost",
    "re-hosted": "rehost",
    "rehosting": "rehost",
    "re-locate": "relocate",
    "relocation": "relocate",
    "re-purchase": "repurchase",
    "repurchasing": "repurchase",
    "re-platform": "replatform",
    "replatforming": "replatform",
    "re-architect": "refactor",
    "rearchitect": "refactor",
    "refactoring": "refactor",
    "retirement": "retire",
    "retention": "retain",
}
COMPLEXITY_LEVELS = ("high", "medium", "low")
COMPLEXITY_LABELS = {
    "high": {"en": "High", "es": "Alta"},
    "medium": {"en": "Medium", "es": "Media"},
    "low": {"en": "Low", "es": "Baja"},
}

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class MigrationPlanFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the migration-plan doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("program", "Programa", "Program", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
        ("start", "Inicio", "Start", None),
        ("end", "Fin", "End", None),
    )

    model_config = ConfigDict(extra="forbid")

    program: str = Field(..., description="Name of the migration programme")
    version: Optional[str] = Field(None, description="Version of the plan")
    status: Optional[str] = Field(None, description="Plan status, for example draft or approved")
    owner: Optional[str] = Field(None, description="Accountable owner of the migration")
    start: Optional[str] = Field(None, description="Programme start date, YYYY-MM-DD")
    end: Optional[str] = Field(None, description="Programme end date, YYYY-MM-DD")

    @field_validator("program")
    @classmethod
    def _program_not_blank(cls, value: str) -> str:
        cleaned = str(value or "").strip()
        if not cleaned:
            raise ValueError("must name the migration programme")
        return cleaned

    @field_validator("version", "status", "owner", mode="before")
    @classmethod
    def _blank_is_absent(cls, value: Any) -> Any:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator("start", "end", mode="before")
    @classmethod
    def _iso_date(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        # An unquoted YAML date arrives as datetime.date, not as text.
        if isinstance(value, datetime):
            value = value.date()
        text = value.isoformat() if isinstance(value, date) else str(value).strip()
        if not text:
            return None
        if not _ISO_DATE.match(text):
            raise ValueError(f"'{text}' is not a date in the form YYYY-MM-DD")
        try:
            return date.fromisoformat(text).isoformat()
        except ValueError as error:
            raise ValueError(f"'{text}' is not a valid date: {error}") from error

    @model_validator(mode="after")
    def _end_not_before_start(self) -> "MigrationPlanFields":
        if self.start and self.end and self.end < self.start:
            raise ValueError("'end' is before 'start'")
        return self


@dataclass(frozen=True)
class Workload:
    """One workload of the migration inventory."""

    id: str
    name: str
    strategy: str
    strategy_raw: str
    wave: int
    depends_on: Tuple[str, ...] = ()
    complexity: str = ""
    owner: str = ""
    target: str = ""


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _spanish(language: Any) -> bool:
    return _text(language).lower().startswith("es")


def normalize_strategy(value: Any) -> Optional[str]:
    """The canonical AWS strategy, or None when the value is not one of the 7 Rs."""
    key = _text(value).lower()
    if key in MIGRATION_STRATEGIES:
        return key
    return STRATEGY_ALIASES.get(key)


def _dependencies(value: Any) -> Tuple[str, ...]:
    if isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    else:
        items = re.split(r"[,;]", str(value or ""))
    return tuple(item.strip() for item in items if item.strip() and item.strip() != "-")


def _declared(frontmatter: Any) -> Optional[str]:
    data = getattr(frontmatter, "data", None) or {}
    path = data.get("workloads") if isinstance(data, Mapping) else None
    return str(path) if path else None


def load_rows(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> Optional[List[Dict[str, Any]]]:
    """The workload rows, or None when the draft declares no data file."""
    from docforge.data import DataError, load_data

    path = _declared(frontmatter)
    if path is None:
        return None
    if draft_path is None:
        raise DataError("data_missing", "'workloads' needs the draft path")
    rows = load_data(Path(draft_path), {"workloads": path}, root)["workloads"]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", "data 'workloads' must be a list of rows")
    return rows


def workloads_from_rows(rows: Sequence[Mapping[str, Any]]) -> List[Workload]:
    """Turn raw rows into workloads, refusing rows the plan cannot schedule."""
    from docforge.data import DataError

    workloads: List[Workload] = []
    seen: Dict[str, str] = {}
    for row in rows:
        identifier = _text(row.get("id"))
        if not identifier:
            raise DataError("data_type", "a workload row has no 'id'")
        if identifier.casefold() in seen:
            raise DataError(
                "data_type",
                f"workload id '{identifier}' is declared more than once; "
                "dependencies would be ambiguous",
            )
        seen[identifier.casefold()] = identifier
        try:
            wave_number = float(_text(row.get("wave")))
        except ValueError as error:
            raise DataError(
                "data_type",
                f"workload '{identifier}' has no integer 'wave': {row.get('wave')!r}",
            ) from error
        if not wave_number.is_integer():
            raise DataError(
                "data_type",
                f"workload '{identifier}' has a non-integer 'wave': {row.get('wave')!r}",
            )
        wave = int(wave_number)
        if wave < 1:
            raise DataError(
                "data_type", f"workload '{identifier}' has wave {wave}; waves start at 1"
            )
        raw_strategy = _text(row.get("strategy"))
        workloads.append(
            Workload(
                id=identifier,
                name=_text(row.get("name")),
                strategy=normalize_strategy(raw_strategy) or "",
                strategy_raw=raw_strategy,
                wave=wave,
                depends_on=_dependencies(row.get("depends_on")),
                complexity=_text(row.get("complexity")).lower(),
                owner=_text(row.get("owner")),
                target=_text(row.get("target")),
            )
        )
    return workloads


def sorted_workloads(workloads: Sequence[Workload]) -> List[Workload]:
    """Inventory order: wave first, then id, so the table never depends on file order."""
    return sorted(workloads, key=lambda item: (item.wave, item.id))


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


def _complexity_label(value: str, language: str) -> str:
    labels = COMPLEXITY_LABELS.get(value)
    if labels is None:
        return value or "—"
    return labels["es" if _spanish(language) else "en"]


def _strategy_label(workload: Workload) -> str:
    if workload.strategy:
        return STRATEGY_LABELS[workload.strategy]
    return workload.strategy_raw or "—"


def build_migration_inventory(workloads: Sequence[Workload], language: str) -> str:
    """The workload inventory table: one row per workload."""
    spanish = _spanish(language)
    headers = (
        [
            "ID",
            "Carga de trabajo",
            "Estrategia",
            "Oleada",
            "Complejidad",
            "Responsable",
            "Destino",
            "Depende de",
        ]
        if spanish
        else [
            "ID",
            "Workload",
            "Strategy",
            "Wave",
            "Complexity",
            "Owner",
            "Target",
            "Depends on",
        ]
    )
    rows = [
        [
            item.id,
            item.name or "—",
            _strategy_label(item),
            format_number(item.wave, 0, language),
            _complexity_label(item.complexity, language),
            item.owner or "—",
            item.target or "—",
            ", ".join(item.depends_on) or "—",
        ]
        for item in sorted_workloads(workloads)
    ]
    return _table(
        headers,
        ["left", "left", "left", "right", "left", "left", "left", "left"],
        rows,
        "Inventario de cargas de trabajo" if spanish else "Workload inventory",
        INVENTORY_TABLE_ID,
    )


def build_migration_waves(workloads: Sequence[Workload], language: str) -> str:
    """One row per wave, with the workloads it moves and how many there are."""
    spanish = _spanish(language)
    by_wave: Dict[int, List[Workload]] = {}
    for item in sorted_workloads(workloads):
        by_wave.setdefault(item.wave, []).append(item)
    headers = (
        ["Oleada", "Cargas de trabajo", "Número"]
        if spanish
        else ["Wave", "Workloads", "Count"]
    )
    rows = []
    for wave in sorted(by_wave):
        members = by_wave[wave]
        rows.append(
            [
                format_number(wave, 0, language),
                "; ".join(
                    f"{item.id} — {item.name}" if item.name else item.id for item in members
                ),
                format_number(len(members), 0, language),
            ]
        )
    return _table(
        headers,
        ["right", "left", "right"],
        rows,
        "Oleadas de migración" if spanish else "Migration waves",
        WAVES_TABLE_ID,
    )


def build_strategy_summary(workloads: Sequence[Workload], language: str) -> str:
    """Count, and share, of the workloads that use each of the 7 Rs."""
    spanish = _spanish(language)
    counts = {strategy: 0 for strategy in MIGRATION_STRATEGIES}
    for item in workloads:
        if item.strategy:
            counts[item.strategy] += 1
    total = sum(counts.values())
    headers = (
        ["Estrategia", "Cargas de trabajo", "Porcentaje"]
        if spanish
        else ["Strategy", "Workloads", "Share"]
    )
    rows = []
    for strategy in MIGRATION_STRATEGIES:
        count = counts[strategy]
        share = (count / total * 100) if total else 0.0
        rows.append(
            [
                STRATEGY_LABELS[strategy],
                format_number(count, 0, language),
                format_percent(share, 1, language),
            ]
        )
    rows.append(
        [
            "**Total**",
            f"**{format_number(total, 0, language)}**",
            f"**{format_percent(100.0 if total else 0.0, 1, language)}**",
        ]
    )
    return _table(
        headers,
        ["left", "right", "right"],
        rows,
        "Cargas de trabajo por estrategia" if spanish else "Workloads per migration strategy",
        STRATEGY_TABLE_ID,
    )


def _empty_note(language: str) -> str:
    return (
        "_No se han declarado cargas de trabajo: añade `data.workloads` con las columnas "
        "id, name, strategy, wave, depends_on, complexity, owner y target._"
        if _spanish(language)
        else "_No workloads declared: add `data.workloads` with the columns id, name, "
        "strategy, wave, depends_on, complexity, owner and target._"
    )


def _language(frontmatter: Any) -> str:
    return str(getattr(frontmatter, "language", "") or "en")


def _section_title(text: str) -> str:
    """A heading's text without its anchor or section number, casefolded."""
    clean = re.sub(r"\{#[^}]*\}", "", text).strip()
    clean = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", clean)
    return clean.strip().casefold()


def _rollback_section(markdown: str) -> Optional[str]:
    """Content under ``{#sec-rollback}``, else under a heading titled ``Rollback``.

    The anchor wins, so an H2 inside another section that mentions rollback cannot
    hide the real one. None means the section is absent.
    """
    lines = markdown.splitlines()
    heading = re.compile(r"^(#{1,6})\s+(.*)$")
    wanted = {"rollback", "reversión"}
    found: List[Tuple[int, int]] = [
        (index, len(match.group(1)))
        for index, line in enumerate(lines)
        if (match := heading.match(line)) is not None
        and "{#sec-rollback}" in match.group(2)
    ]
    if not found:
        found = [
            (index, len(match.group(1)))
            for index, line in enumerate(lines)
            if (match := heading.match(line)) is not None
            and _section_title(match.group(2)) in wanted
        ]
    if not found:
        return None
    start, level = found[0]
    body: List[str] = []
    for following in lines[start + 1 :]:
        next_heading = heading.match(following)
        if next_heading is not None and len(next_heading.group(1)) <= level:
            break
        body.append(following)
    return re.sub(r"<!--.*?-->", "", "\n".join(body), flags=re.DOTALL).strip()


def _dependency_cycle(graph: Mapping[str, Sequence[str]]) -> Optional[List[str]]:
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


def check_migration_plan(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the plan rules: strategies, dependencies, wave order and rollback."""
    from docforge.data import DataError
    from docforge.models.document import ValidationIssue

    def issue(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    try:
        workloads = workloads_from_rows(load_rows(ir.frontmatter, ir.source_file, root) or [])
    except DataError as error:
        issue("error", "migration_data", str(error))
        workloads = []

    # Ids are unique without regard to case, so dependencies resolve the same way.
    by_id: Dict[str, Workload] = {item.id.casefold(): item for item in workloads}
    for item in workloads:
        if not item.strategy:
            issue(
                "error",
                "migration_unknown_strategy",
                f"Workload '{item.id}' uses unknown strategy '{item.strategy_raw}'; "
                f"use one of {', '.join(MIGRATION_STRATEGIES)}",
            )
        for dependency in item.depends_on:
            target = by_id.get(dependency.casefold())
            if target is None:
                issue(
                    "error",
                    "migration_unknown_dependency",
                    f"Workload '{item.id}' depends on unknown workload '{dependency}'",
                )
            elif target.wave > item.wave:
                issue(
                    "error",
                    "migration_dependency_order",
                    f"Workload '{item.id}' is in wave {item.wave} but depends on "
                    f"'{dependency}' in later wave {target.wave}",
                )

    graph = {
        item.id.casefold(): [
            dependency.casefold()
            for dependency in item.depends_on
            if dependency.casefold() in by_id
        ]
        for item in workloads
    }
    cycle = _dependency_cycle(graph)
    if cycle is not None:
        path = " → ".join(by_id[node].id for node in cycle)
        issue(
            "error",
            "migration_dependency_cycle",
            f"Dependencies form a cycle: {path}",
        )

    rollback = _rollback_section(ir.markdown_content)
    if rollback == "":
        issue(
            "warning",
            "migration_rollback_empty",
            "The rollback section is empty; state how each wave is reversed",
        )


def expand_migration_plan(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the plan markers with the tables computed from ``data.workloads``."""
    if getattr(frontmatter, "doc_type", "") != "migration-plan":
        return markdown
    markers = (INVENTORY_MARKER, WAVES_MARKER, STRATEGY_MARKER)
    if not any(marker in markdown for marker in markers):
        return markdown
    from docforge.data import DataError
    from docforge.packs import PackError

    language = _language(frontmatter)
    try:
        workloads = workloads_from_rows(load_rows(frontmatter, draft_path, root) or [])
    except DataError as error:
        raise PackError(str(error)) from error

    if workloads:
        inventory = build_migration_inventory(workloads, language)
        waves = build_migration_waves(workloads, language)
        strategies = build_strategy_summary(workloads, language)
    else:
        inventory = waves = strategies = _empty_note(language)
    return (
        markdown.replace(INVENTORY_MARKER, inventory)
        .replace(WAVES_MARKER, waves)
        .replace(STRATEGY_MARKER, strategies)
    )


__all__ = [
    "COMPLEXITY_LEVELS",
    "MIGRATION_STRATEGIES",
    "MigrationPlanFields",
    "Workload",
    "build_migration_inventory",
    "build_migration_waves",
    "build_strategy_summary",
    "check_migration_plan",
    "expand_migration_plan",
    "load_rows",
    "normalize_strategy",
    "sorted_workloads",
    "workloads_from_rows",
]
