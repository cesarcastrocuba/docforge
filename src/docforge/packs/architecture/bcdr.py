"""Business continuity and disaster recovery plan, doc type ``bcdr``.

The plan follows ISO 22301:2019 (business continuity management systems) for the
scope, the continuity strategies, the recovery procedures, the exercising and
the maintenance cycle, and the business impact analysis of ISO/TS 22317:2021 for
the prioritised services (recorded as tiers), the maximum tolerable period of
disruption (MTPD), the recovery time objective (RTO) and the recovery point
objective (RPO). The four continuity strategies follow AWS disaster recovery
guidance. The impact analysis and the exercise record are generated from
``data.services``.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from docforge.data import number as format_number
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

BIA_MARKER = "<!-- bcdr-bia -->"
TESTS_MARKER = "<!-- bcdr-tests -->"

BIA_TABLE_ID = "tbl-bcdr-bia"
TESTS_TABLE_ID = "tbl-bcdr-tests"

# The four continuity strategies of the plan (DR strategy ladder, site cost rising).
CONTINUITY_STRATEGIES = ("backup-restore", "pilot-light", "warm-standby", "multi-site")
STRATEGY_LABELS = {
    "backup-restore": {"en": "Backup and restore", "es": "Copia de seguridad y restauración"},
    "pilot-light": {"en": "Pilot light", "es": "Sitio piloto"},
    "warm-standby": {"en": "Warm standby", "es": "Standby cálido"},
    "multi-site": {"en": "Multi-site", "es": "Multisitio"},
}
STRATEGY_ALIASES = {
    "backup": "backup-restore",
    "backup_and_restore": "backup-restore",
    "backup-and-restore": "backup-restore",
    "pilot_light": "pilot-light",
    "pilot": "pilot-light",
    "warm_standby": "warm-standby",
    "warm": "warm-standby",
    "multisite": "multi-site",
    "multi_site": "multi-site",
}
TEST_RESULTS = ("pass", "partial", "fail")
RESULT_LABELS = {
    "pass": {"en": "Pass", "es": "Superada"},
    "partial": {"en": "Partial", "es": "Parcial"},
    "fail": {"en": "Fail", "es": "Fallida"},
}
TIER_LABELS = {
    "1": {"en": "Tier 1", "es": "Nivel 1"},
    "2": {"en": "Tier 2", "es": "Nivel 2"},
    "3": {"en": "Tier 3", "es": "Nivel 3"},
}

# One year, the review interval the plan assumes unless review_date says otherwise.
UNTESTED_MONTHS = 12

_DURATION = re.compile(r"^(\d+(?:[.,]\d+)?)(s|m|min|mins|h|hr|hrs|d|w)$", re.IGNORECASE)
_UNIT_MINUTES = {
    "s": 1.0 / 60.0,
    "m": 1.0,
    "min": 1.0,
    "mins": 1.0,
    "h": 60.0,
    "hr": 60.0,
    "hrs": 60.0,
    "d": 1440.0,
    "w": 10080.0,
}
_CANONICAL_UNIT = {"min": "m", "mins": "m", "hr": "h", "hrs": "h"}
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class BcdrFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the bcdr doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("organisation", "Organización", "Organisation", None),
        ("system", "Sistema", "System", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
        ("review_date", "Fecha de revisión", "Review date", None),
    )

    model_config = ConfigDict(extra="forbid")

    organisation: Optional[str] = Field(None, description="Organisation the plan protects")
    system: Optional[str] = Field(None, description="System or service the plan protects")
    version: Optional[str] = Field(None, description="Version of the plan")
    status: Optional[str] = Field(None, description="Plan status, for example draft or approved")
    owner: Optional[str] = Field(None, description="Accountable owner of the plan")
    review_date: Optional[str] = Field(
        None, description="Date the plan was last reviewed, YYYY-MM-DD"
    )

    @field_validator("organisation", "system", "version", "status", "owner", mode="before")
    @classmethod
    def _blank_is_absent(cls, value: Any) -> Any:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator("review_date", mode="before")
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
    def _require_a_scope(self) -> "BcdrFields":
        if not self.organisation and not self.system:
            raise ValueError("declare 'organisation' or 'system'")
        return self


@dataclass(frozen=True)
class Duration:
    """A recovery objective: minutes for comparison, value and unit for display."""

    minutes: float
    value: float
    unit: str


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _spanish(language: Any) -> bool:
    return _text(language).lower().startswith("es")


def _duration_decimals(value: float) -> int:
    for decimals in (0, 1, 2):
        if round(value, decimals) == value:
            return decimals
    return 2


def format_duration(duration: Duration, language: str = "en") -> str:
    """``4h`` in English, ``1,5h`` in Spanish: the amount follows the document language."""
    decimals = _duration_decimals(duration.value)
    return f"{format_number(duration.value, decimals, language)}{duration.unit}"


def parse_duration(value: Any) -> Optional[Duration]:
    """A duration such as ``30m``, ``4h`` or ``2d``; None when empty or invalid."""
    text = _text(value).replace(" ", "")
    if not text:
        return None
    match = _DURATION.match(text)
    if match is None:
        return None
    number = float(match.group(1).replace(",", "."))
    unit = match.group(2).lower()
    return Duration(
        minutes=number * _UNIT_MINUTES[unit],
        value=number,
        unit=_CANONICAL_UNIT.get(unit, unit),
    )


def normalize_strategy(value: Any) -> Optional[str]:
    """The canonical continuity strategy, or None when the value is not one of the four."""
    key = _text(value).lower()
    if key in CONTINUITY_STRATEGIES:
        return key
    return STRATEGY_ALIASES.get(key)


def normalize_result(value: Any) -> Optional[str]:
    """The canonical test result, or None when the value is not pass, partial or fail."""
    key = _text(value).lower()
    return key if key in TEST_RESULTS else None


def _dependencies(value: Any) -> Tuple[str, ...]:
    if isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    else:
        items = re.split(r"[,;]", str(value or ""))
    return tuple(item.strip() for item in items if item.strip() and item.strip() != "-")


def _date_text(value: Any) -> Optional[str]:
    """A date cell as ISO text; a YAML data file may hand over a date or datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    return text or None


@dataclass(frozen=True)
class Service:
    """One service of the business impact analysis."""

    service: str
    tier: str
    mtpd: Optional[Duration]
    rto: Optional[Duration]
    rpo: Optional[Duration]
    strategy: str
    strategy_raw: str
    depends_on: Tuple[str, ...] = ()
    last_test: Optional[str] = None
    test_result: str = ""
    test_result_raw: str = ""


def _declared(frontmatter: Any) -> Optional[str]:
    data = getattr(frontmatter, "data", None) or {}
    path = data.get("services") if isinstance(data, Mapping) else None
    return str(path) if path else None


def load_rows(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> Optional[List[Dict[str, Any]]]:
    """The service rows, or None when the draft declares no data file."""
    from docforge.data import DataError, load_data

    path = _declared(frontmatter)
    if path is None:
        return None
    if draft_path is None:
        raise DataError("data_missing", "'services' needs the draft path")
    rows = load_data(Path(draft_path), {"services": path}, root)["services"]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", "data 'services' must be a list of rows")
    return rows


def services_from_rows(rows: Sequence[Mapping[str, Any]]) -> List[Service]:
    """Turn raw rows into services, refusing rows the impact analysis cannot read."""
    from docforge.data import DataError

    services: List[Service] = []
    seen: Dict[str, str] = {}
    for row in rows:
        name = _text(row.get("service"))
        if not name:
            raise DataError("data_type", "a service row has no 'service' name")
        if name.casefold() in seen:
            raise DataError(
                "data_type",
                f"service '{name}' is declared more than once; dependencies would be ambiguous",
            )
        seen[name.casefold()] = name

        objectives: Dict[str, Optional[Duration]] = {}
        for column in ("mtpd", "rto", "rpo"):
            raw = _text(row.get(column))
            objective = parse_duration(raw)
            if raw and objective is None:
                raise DataError(
                    "data_type",
                    f"service '{name}' has an invalid '{column}' duration '{raw}'; "
                    "use a form such as 30m, 4h or 2d",
                )
            objectives[column] = objective

        last_test = _date_text(row.get("last_test"))
        if last_test is not None:
            if not _ISO_DATE.match(last_test):
                raise DataError(
                    "data_type",
                    f"service '{name}' has an invalid 'last_test' date '{last_test}'; "
                    "use YYYY-MM-DD",
                )
            try:
                last_test = date.fromisoformat(last_test).isoformat()
            except ValueError as error:
                raise DataError(
                    "data_type",
                    f"service '{name}' has an invalid 'last_test' date '{last_test}': {error}",
                ) from error

        raw_strategy = _text(row.get("strategy"))
        raw_result = _text(row.get("test_result"))
        services.append(
            Service(
                service=name,
                tier=_text(row.get("tier")),
                mtpd=objectives["mtpd"],
                rto=objectives["rto"],
                rpo=objectives["rpo"],
                strategy=normalize_strategy(raw_strategy) or "",
                strategy_raw=raw_strategy,
                depends_on=_dependencies(row.get("depends_on")),
                last_test=last_test,
                test_result=normalize_result(raw_result) or "",
                test_result_raw=raw_result,
            )
        )
    return services


def _tier_key(value: str) -> Tuple[int, int, str]:
    """Numeric tiers sort as numbers (2 before 10); anything else sorts last, by text."""
    text = _text(value)
    if text.isdigit():
        return (0, int(text), "")
    return (1, 0, text.casefold())


def sorted_services(services: Sequence[Service]) -> List[Service]:
    """Impact-analysis order: tier first, then service name, independent of file order."""
    return sorted(
        services, key=lambda item: (_tier_key(item.tier), item.service.casefold())
    )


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


def _tier_label(value: str, language: str) -> str:
    labels = TIER_LABELS.get(value.casefold())
    if labels is None:
        return value or "—"
    return labels["es" if _spanish(language) else "en"]


def _objective_label(value: Optional[Duration], language: str) -> str:
    return format_duration(value, language) if value is not None else "—"


def _strategy_label(service: Service, language: str) -> str:
    labels = STRATEGY_LABELS.get(service.strategy)
    if labels is None:
        return service.strategy_raw or "—"
    return labels["es" if _spanish(language) else "en"]


def _result_label(service: Service, language: str) -> str:
    labels = RESULT_LABELS.get(service.test_result)
    if labels is None:
        return service.test_result_raw or "—"
    return labels["es" if _spanish(language) else "en"]


def build_bia_table(services: Sequence[Service], language: str) -> str:
    """The business impact analysis table: service, tier, MTPD, RTO, RPO and strategy."""
    spanish = _spanish(language)
    headers = (
        ["Servicio", "Nivel", "MTPD", "RTO", "RPO", "Estrategia"]
        if spanish
        else ["Service", "Tier", "MTPD", "RTO", "RPO", "Strategy"]
    )
    rows = [
        [
            item.service,
            _tier_label(item.tier, language),
            _objective_label(item.mtpd, language),
            _objective_label(item.rto, language),
            _objective_label(item.rpo, language),
            _strategy_label(item, language),
        ]
        for item in sorted_services(services)
    ]
    return _table(
        headers,
        ["left", "left", "right", "right", "right", "left"],
        rows,
        "Análisis de impacto en el negocio" if spanish else "Business impact analysis",
        BIA_TABLE_ID,
    )


def build_tests_table(services: Sequence[Service], language: str) -> str:
    """The exercise record: the last test date and its result per service."""
    spanish = _spanish(language)
    headers = (
        ["Servicio", "Última prueba", "Resultado"]
        if spanish
        else ["Service", "Last test", "Result"]
    )
    rows = [
        [item.service, item.last_test or "—", _result_label(item, language)]
        for item in sorted_services(services)
    ]
    return _table(
        headers,
        ["left", "left", "left"],
        rows,
        "Registro de pruebas de continuidad" if spanish else "Continuity exercise record",
        TESTS_TABLE_ID,
    )


def _empty_note(language: str) -> str:
    return (
        "_No se han declarado servicios: añade `data.services` con las columnas service, "
        "tier, mtpd, rto, rpo, strategy, depends_on, last_test y test_result._"
        if _spanish(language)
        else "_No services declared: add `data.services` with the columns service, tier, "
        "mtpd, rto, rpo, strategy, depends_on, last_test and test_result._"
    )


def minus_months(value: date, months: int) -> date:
    """The date ``months`` calendar months before ``value``, clamped to the month end."""
    year = value.year - months // 12
    month = value.month - months % 12
    if month <= 0:
        year -= 1
        month += 12
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def check_bcdr(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the plan rules: objectives, dependencies, strategy and exercise record."""
    from docforge.data import DataError
    from docforge.models.document import ValidationIssue

    def issue(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    try:
        services = services_from_rows(load_rows(ir.frontmatter, ir.source_file, root) or [])
    except DataError as error:
        issue("error", "bcdr_data", str(error))
        services = []

    by_name = {item.service.casefold(): item for item in services}
    for item in services:
        if (
            item.rto is not None
            and item.mtpd is not None
            and item.rto.minutes > item.mtpd.minutes
        ):
            issue(
                "error",
                "bcdr_rto_exceeds_mtpd",
                f"Service '{item.service}' has an RTO of {format_duration(item.rto, 'en')} "
                f"above its MTPD of {format_duration(item.mtpd, 'en')}",
            )
        if not item.strategy:
            issue(
                "error",
                "bcdr_strategy_invalid",
                f"Service '{item.service}' uses unknown strategy '{item.strategy_raw}'; "
                f"use one of {', '.join(CONTINUITY_STRATEGIES)}",
            )
        if item.test_result_raw and not item.test_result:
            issue(
                "error",
                "bcdr_test_result_invalid",
                f"Service '{item.service}' has unknown test result '{item.test_result_raw}'; "
                f"use one of {', '.join(TEST_RESULTS)}",
            )
        for dependency in item.depends_on:
            target = by_name.get(dependency.casefold())
            if target is None:
                issue(
                    "error",
                    "bcdr_unknown_dependency",
                    f"Service '{item.service}' depends on unknown service '{dependency}'",
                )
            elif (
                item.rto is not None
                and target.rto is not None
                and target.rto.minutes > item.rto.minutes
            ):
                issue(
                    "warning",
                    "bcdr_dependency_slower",
                    f"Service '{item.service}' recovers in "
                    f"{format_duration(item.rto, 'en')} but depends on '{dependency}', "
                    f"which needs {format_duration(target.rto, 'en')}",
                )

    reference = _text(getattr(ir.frontmatter, "review_date", "") or "")
    threshold = None
    if reference:
        try:
            threshold = minus_months(date.fromisoformat(reference), UNTESTED_MONTHS)
        except ValueError:
            threshold = None
    for item in services:
        if item.last_test is None:
            issue(
                "warning",
                "bcdr_untested",
                f"Service '{item.service}' has no recorded continuity test",
            )
        elif threshold is not None and date.fromisoformat(item.last_test) < threshold:
            issue(
                "warning",
                "bcdr_untested",
                f"Service '{item.service}' was last tested on {item.last_test}, more than "
                f"{UNTESTED_MONTHS} months before the review date {reference}",
            )


def expand_bcdr_tables(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the plan markers with the tables computed from ``data.services``."""
    if getattr(frontmatter, "doc_type", "") != "bcdr":
        return markdown
    if BIA_MARKER not in markdown and TESTS_MARKER not in markdown:
        return markdown
    from docforge.data import DataError
    from docforge.packs import PackError

    language = str(getattr(frontmatter, "language", "") or "en")
    try:
        services = services_from_rows(load_rows(frontmatter, draft_path, root) or [])
    except DataError as error:
        raise PackError(str(error)) from error

    if services:
        bia = build_bia_table(services, language)
        tests = build_tests_table(services, language)
    else:
        bia = tests = _empty_note(language)
    return markdown.replace(BIA_MARKER, bia).replace(TESTS_MARKER, tests)


__all__ = [
    "BcdrFields",
    "CONTINUITY_STRATEGIES",
    "Duration",
    "Service",
    "TEST_RESULTS",
    "build_bia_table",
    "build_tests_table",
    "check_bcdr",
    "expand_bcdr_tables",
    "format_duration",
    "load_rows",
    "minus_months",
    "normalize_result",
    "normalize_strategy",
    "parse_duration",
    "services_from_rows",
    "sorted_services",
]
