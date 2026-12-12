"""Application portfolio assessment, doc type ``app-portfolio``.

The model follows the Gartner TIME model (Tolerate, Invest, Migrate, Eliminate)
over two axes, business value and technical fit, and records the result as the
TOGAF Application Portfolio Catalog. When a row does not state its TIME
decision, the quadrant is derived from the two scores:

* business value >= 3 and technical fit >= 3: Invest;
* business value >= 3 and technical fit < 3: Migrate;
* business value < 3 and technical fit >= 3: Tolerate;
* otherwise: Eliminate.

The catalog, the 2 x 2 TIME matrix and the cost per quadrant are generated from
the rows declared in ``data.applications``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.data import money as format_money
from docforge.data import number as format_number
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin
from docforge.packs.architecture.tco import ISO_4217_CODES

CATALOG_MARKER = "<!-- portfolio-catalog -->"
TIME_MARKER = "<!-- portfolio-time -->"
COST_MARKER = "<!-- portfolio-cost -->"
CATALOG_TABLE_ID = "tbl-portfolio-catalog"
ASSESSMENT_TABLE_ID = "tbl-portfolio-assessment"
TIME_TABLE_ID = "tbl-portfolio-time"
COST_TABLE_ID = "tbl-portfolio-cost"

TIME_QUADRANTS = ("Invest", "Migrate", "Tolerate", "Eliminate")
TIME_BY_KEY = {name.casefold(): name for name in TIME_QUADRANTS}
TIME_LABELS = {
    "Invest": {"en": "Invest", "es": "Invertir"},
    "Migrate": {"en": "Migrate", "es": "Migrar"},
    "Tolerate": {"en": "Tolerate", "es": "Tolerar"},
    "Eliminate": {"en": "Eliminate", "es": "Eliminar"},
}


class AppPortfolioFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the app-portfolio doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("organisation", "Organización", "Organisation", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
        ("currency", "Moneda", "Currency", None),
    )

    model_config = ConfigDict(extra="forbid")

    organisation: Optional[str] = Field(None, description="Organisation the portfolio belongs to")
    version: Optional[str] = Field(None, description="Document version")
    status: Optional[str] = Field(None, description="Assessment status")
    owner: Optional[str] = Field(None, description="Owner of the portfolio assessment")
    currency: str = Field(..., description="ISO 4217 currency code for every annual cost")

    @field_validator("organisation", "version", "status", "owner", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)

    @field_validator("currency")
    @classmethod
    def _iso_currency(cls, value: Any) -> str:
        code = str(value or "").strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", code) or code not in ISO_4217_CODES:
            raise ValueError(
                f"'{value}' is not a three-letter ISO 4217 currency code, for example EUR"
            )
        return code


@dataclass(frozen=True)
class Application:
    """One row of the portfolio catalog, with its TIME quadrant."""

    id: str
    name: str
    owner: str
    capability: str
    business_value: Optional[int]
    technical_fit: Optional[int]
    annual_cost: Optional[float]
    users: Optional[float]
    lifecycle: str = ""
    time_text: str = ""
    declared_time: Optional[str] = None

    @property
    def time(self) -> Optional[str]:
        """The declared decision, else the quadrant the two scores select."""
        return self.declared_time or derive_time(self.business_value, self.technical_fit)


def ordered_applications(applications: Sequence[Application]) -> List[Application]:
    """The applications in a stable order, independent of the data file's row order."""
    return sorted(
        applications,
        key=lambda item: (item.id.casefold(), item.id, item.name.casefold()),
    )


def _language(frontmatter: Any) -> str:
    return str(getattr(frontmatter, "language", "") or "en")


def _spanish(language: Any) -> bool:
    return str(language or "").lower().startswith("es")


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _declared(frontmatter: Any, name: str) -> Optional[str]:
    data = getattr(frontmatter, "data", None) or {}
    path = data.get(name) if isinstance(data, Mapping) else None
    return str(path) if path else None


def load_rows(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> Optional[List[Dict[str, Any]]]:
    """The application rows, or None when the draft declares no data file."""
    from docforge.data import DataError, load_data

    path = _declared(frontmatter, "applications")
    if path is None:
        return None
    if draft_path is None:
        raise DataError("data_missing", "'applications' needs the draft path")
    rows = load_data(Path(draft_path), {"applications": path}, root)["applications"]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", "data 'applications' must be a list of rows")
    return rows


def _normalize_number(token: str) -> str:
    """A plain decimal string from English (``1,234.50``) or European (``1.234,50``) notation."""
    if "." in token and "," in token:
        decimal = "," if token.rfind(",") > token.rfind(".") else "."
        thousands = "." if decimal == "," else ","
        return token.replace(thousands, "").replace(decimal, ".")
    if "." in token or "," in token:
        separator = "." if "." in token else ","
        groups = token.split(separator)
        if (
            len(groups) > 1
            and all(len(group) == 3 for group in groups[1:])
            and len(groups[0]) <= 3
            and groups[0] != "0"
        ):
            return "".join(groups)
        return "".join(groups[:-1]) + "." + groups[-1]
    return token.lstrip("0") or "0"


def _number(value: Any, field_name: str) -> Optional[float]:
    """A number from a data cell, in English or European notation; None when empty."""
    from docforge.data import DataError

    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool):
        raise DataError("data_type", f"'{field_name}' is not a number: {value!r}")
    if isinstance(value, (int, float)):
        return float(value)
    text = re.sub(r"[^\d.,+\-]", "", str(value))
    match = re.search(r"[+-]?\d+(?:[.,]\d+)*", text)
    if match is None:
        raise DataError("data_type", f"'{field_name}' is not a number: {value!r}")
    try:
        return float(_normalize_number(match.group(0)))
    except ValueError as error:
        raise DataError("data_type", f"'{field_name}' is not a number: {value!r}") from error


def _score(value: Any) -> Optional[int]:
    """An integer score, or None when the cell is empty or not an integer.

    A decimal comma is accepted, so a spreadsheet that writes ``3,0`` scores 3.
    """
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    text = str(value).strip()
    if not text:
        return None
    try:
        number = float(_normalize_number(text))
    except ValueError:
        return None
    return int(number) if number.is_integer() else None


def parse_time(value: Any) -> Optional[str]:
    """The standard TIME name for a declared decision, or None when it is unknown."""
    return TIME_BY_KEY.get(_text(value).casefold())


def derive_time(business_value: Optional[int], technical_fit: Optional[int]) -> Optional[str]:
    """The TIME quadrant the two 1 to 5 scores select, following the documented rule."""
    if business_value is None or technical_fit is None:
        return None
    if business_value >= 3:
        return "Invest" if technical_fit >= 3 else "Migrate"
    return "Tolerate" if technical_fit >= 3 else "Eliminate"


def applications_from_rows(rows: Sequence[Mapping[str, Any]]) -> List[Application]:
    """Turn raw rows into applications, refusing rows without an id."""
    from docforge.data import DataError

    applications: List[Application] = []
    for row in rows:
        identifier = _text(row.get("id"))
        if not identifier:
            raise DataError("data_type", "an application row has no 'id'")
        applications.append(
            Application(
                id=identifier,
                name=_text(row.get("name")),
                owner=_text(row.get("owner")),
                capability=_text(row.get("capability")),
                business_value=_score(row.get("business_value")),
                technical_fit=_score(row.get("technical_fit")),
                annual_cost=_number(row.get("annual_cost"), "annual_cost"),
                users=_number(row.get("users"), "users"),
                lifecycle=_text(row.get("lifecycle")),
                time_text=_text(row.get("time")),
                declared_time=parse_time(row.get("time")),
            )
        )
    return applications


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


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


def _time_label(value: Optional[str], language: str) -> str:
    if value is None:
        return "—"
    labels = TIME_LABELS.get(value)
    if labels is None:
        return value
    return labels["es" if _spanish(language) else "en"]


def _cost(value: Optional[float], currency: str, language: str) -> str:
    return "—" if value is None else format_money(value, currency, language)


def build_portfolio_catalog(applications: Sequence[Application], language: str = "en") -> str:
    """The identity half of the catalog, in data-file order.

    The catalog is split in two so that no table carries nine columns: the PDF keeps
    its column widths readable and Word, which gives every column the same width,
    does not break labels in the middle of a word.
    """
    spanish = _spanish(language)
    headers = (
        ["ID", "Aplicación", "Responsable", "Capacidad", "Ciclo de vida"]
        if spanish
        else ["ID", "Application", "Owner", "Capability", "Lifecycle"]
    )
    body = [
        [
            item.id,
            item.name or "—",
            item.owner or "—",
            item.capability or "—",
            item.lifecycle or "—",
        ]
        for item in ordered_applications(applications)
    ]
    return _table(
        headers,
        ["left", "left", "left", "left", "left"],
        body,
        "Catálogo de aplicaciones" if spanish else "Application catalog",
        CATALOG_TABLE_ID,
    )


def build_portfolio_assessment(
    applications: Sequence[Application], currency: str, language: str = "en"
) -> str:
    """The assessment half of the catalog: scores, cost, users and TIME."""
    spanish = _spanish(language)
    headers = (
        [
            "ID",
            "Valor de negocio",
            "Encaje técnico",
            "Coste anual",
            "Usuarios",
            "TIME",
        ]
        if spanish
        else [
            "ID",
            "Business value",
            "Technical fit",
            "Annual cost",
            "Users",
            "TIME",
        ]
    )
    body = [
        [
            item.id,
            str(item.business_value) if item.business_value is not None else "—",
            str(item.technical_fit) if item.technical_fit is not None else "—",
            _cost(item.annual_cost, currency, language),
            format_number(item.users, 0, language) if item.users is not None else "—",
            _time_label(item.time, language),
        ]
        for item in ordered_applications(applications)
    ]
    return _table(
        headers,
        ["left", "center", "center", "right", "right", "left"],
        body,
        "Evaluación de aplicaciones" if spanish else "Application assessment",
        ASSESSMENT_TABLE_ID,
    )


def build_portfolio_time(applications: Sequence[Application], language: str = "en") -> str:
    """The 2 x 2 TIME matrix, with the applications of each quadrant."""
    spanish = _spanish(language)
    headers = (
        ["Valor de negocio / Encaje técnico", "Encaje fuerte (3-5)", "Encaje débil (1-2)"]
        if spanish
        else ["Business value / Technical fit", "Strong fit (3-5)", "Weak fit (1-2)"]
    )
    quadrants = (
        (("Invest", "Migrate"), "Alto valor (3-5)" if spanish else "High value (3-5)"),
        (("Tolerate", "Eliminate"), "Bajo valor (1-2)" if spanish else "Low value (1-2)"),
    )
    body = []
    for (left, right), row_label in quadrants:
        cells = []
        for quadrant in (left, right):
            names = [
                item.name or item.id
                for item in ordered_applications(applications)
                if item.time == quadrant
            ]
            label = _time_label(quadrant, language)
            cells.append(f"**{label}**: " + (", ".join(names) if names else "—"))
        body.append([row_label, *cells])
    return _table(
        headers,
        ["left", "left", "left"],
        body,
        "Matriz TIME" if spanish else "TIME matrix",
        TIME_TABLE_ID,
    )


def build_portfolio_cost(
    applications: Sequence[Application], currency: str, language: str = "en"
) -> str:
    """The application count and annual cost per quadrant, with a total row."""
    spanish = _spanish(language)
    headers = (
        ["Cuadrante TIME", "Aplicaciones", "Coste anual"]
        if spanish
        else ["TIME quadrant", "Applications", "Annual cost"]
    )
    body: List[List[str]] = []
    total_count = 0
    total_cost = 0.0
    for quadrant in TIME_QUADRANTS:
        members = [item for item in applications if item.time == quadrant]
        cost = sum(item.annual_cost or 0.0 for item in members)
        total_count += len(members)
        total_cost += cost
        body.append(
            [
                _time_label(quadrant, language),
                format_number(len(members), 0, language),
                format_money(cost, currency, language),
            ]
        )
    body.append(
        [
            "**Total**",
            f"**{format_number(total_count, 0, language)}**",
            f"**{format_money(total_cost, currency, language)}**",
        ]
    )
    return _table(
        headers,
        ["left", "right", "right"],
        body,
        "Coste anual por cuadrante" if spanish else "Annual cost per quadrant",
        COST_TABLE_ID,
    )


def _no_data_note(language: str) -> str:
    return (
        "_No se han declarado aplicaciones: añade `data.applications` con las columnas "
        "id, name, owner, capability, business_value, technical_fit, annual_cost, users y "
        "time._"
        if _spanish(language)
        else "_No applications declared: add `data.applications` with the columns id, name, "
        "owner, capability, business_value, technical_fit, annual_cost, users and time._"
    )


def expand_portfolio_tables(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the portfolio markers with tables computed from ``data.applications``."""
    if getattr(frontmatter, "doc_type", "") != "app-portfolio":
        return markdown
    markers = (CATALOG_MARKER, TIME_MARKER, COST_MARKER)
    if not any(marker in markdown for marker in markers):
        return markdown

    from docforge.data import DataError
    from docforge.packs import PackError

    language = _language(frontmatter)
    currency = str(getattr(frontmatter, "currency", "") or "EUR")
    try:
        applications = applications_from_rows(
            load_rows(frontmatter, draft_path, root) or []
        )
    except DataError as error:
        raise PackError(str(error)) from error

    if applications:
        catalog = (
            build_portfolio_catalog(applications, language)
            + "\n\n"
            + build_portfolio_assessment(applications, currency, language)
        )
        tables = {
            CATALOG_MARKER: catalog,
            TIME_MARKER: build_portfolio_time(applications, language),
            COST_MARKER: build_portfolio_cost(applications, currency, language),
        }
    else:
        note = _no_data_note(language)
        tables = {marker: note for marker in markers}
    for marker, table in tables.items():
        markdown = markdown.replace(marker, table)
    return markdown


def check_app_portfolio(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the portfolio rules: scores, duplicate ids and explicit TIME."""
    from docforge.data import DataError
    from docforge.models.document import ValidationIssue

    def issue(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    try:
        rows = load_rows(ir.frontmatter, ir.source_file, root)
        applications = applications_from_rows(rows or [])
    except DataError as error:
        issue("error", "portfolio_data", str(error))
        return

    seen: Dict[str, str] = {}
    for item in applications:
        key = item.id.casefold()
        if key in seen:
            issue(
                "error",
                "portfolio_duplicate_id",
                f"Application id '{item.id}' is declared more than once "
                f"(also as '{seen[key]}'); ids are compared without regard to case",
            )
        else:
            seen[key] = item.id

        for attribute, label in (
            ("business_value", "business value"),
            ("technical_fit", "technical fit"),
        ):
            score = getattr(item, attribute)
            if score is None:
                issue(
                    "error",
                    "portfolio_score_range",
                    f"Application '{item.id}' has no valid {label}; use an integer from 1 to 5",
                )
            elif not 1 <= score <= 5:
                issue(
                    "error",
                    "portfolio_score_range",
                    f"Application '{item.id}' has {label} {score}; use an integer from 1 to 5",
                )

    for item in applications:
        declared = item.time_text
        if not declared:
            continue
        if item.declared_time is None:
            issue(
                "error",
                "portfolio_time_invalid",
                f"Application '{item.id}' declares time '{declared}'; use one of "
                f"{', '.join(TIME_QUADRANTS)}",
            )
            continue
        derived = derive_time(item.business_value, item.technical_fit)
        if derived is not None and derived != item.declared_time:
            issue(
                "warning",
                "portfolio_time_disagrees",
                f"Application '{item.id}' declares time '{item.declared_time}' but its scores "
                f"select '{derived}'",
            )


__all__ = [
    "Application",
    "AppPortfolioFields",
    "ASSESSMENT_TABLE_ID",
    "CATALOG_MARKER",
    "COST_MARKER",
    "TIME_MARKER",
    "TIME_QUADRANTS",
    "applications_from_rows",
    "build_portfolio_assessment",
    "build_portfolio_catalog",
    "build_portfolio_cost",
    "build_portfolio_time",
    "check_app_portfolio",
    "derive_time",
    "expand_portfolio_tables",
    "load_rows",
    "ordered_applications",
    "parse_time",
]
