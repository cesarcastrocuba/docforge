"""Technical debt register, doc type ``tech-debt-register``.

The type records technical debt items so that they can be ranked and repaid:

- each item uses the technical debt item template of Philippe Kruchten, Robert
  Nord and Ipek Ozkaya, *Managing Technical Debt: Reducing Friction in Software
  Development* (Addison-Wesley, 2019), as the SEI publishes it: name,
  description, consequences, remediation approach and reporter or assignee;
- principal (the cost of repaying the debt now) and interest (the extra cost
  paid each period while it stays) follow the same book and Ward Cunningham's
  metaphor;
- the type of debt uses the taxonomy of Zengyang Li, Paris Avgeriou and Peng
  Liang, "A systematic mapping study on technical debt and its management"
  (*Journal of Systems and Software* 101, 2015): requirements, architectural,
  design, code, test, build, documentation, infrastructure and versioning debt;
- the quadrant is Martin Fowler's technical debt quadrant (2009): deliberate or
  inadvertent, prudent or reckless.

Rows live in ``data.items``: ``id``, ``name``, ``description``,
``consequences``, ``remediation``, ``assignee``, ``reporter``, ``type``,
``quadrant``, ``principal``, ``interest``, ``status``, ``found``, ``target`` and
``risk`` (an id in the risk register). The markers ``<!-- debt-summary -->``,
``<!-- debt-register -->``, ``<!-- debt-quadrant -->`` and
``<!-- debt-items -->`` become tables. Ranking the register by interest, highest
first, is DocForge's choice: the book asks that the items costing most to keep
are repaid first.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field

from docforge.packs.architecture import tabular as t
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

TYPES = (
    "requirements",
    "architectural",
    "design",
    "code",
    "test",
    "build",
    "documentation",
    "infrastructure",
    "versioning",
)
TYPE_LABELS = {
    "requirements": ("Requirements", "Requisitos"),
    "architectural": ("Architectural", "Arquitectura"),
    "design": ("Design", "Diseño"),
    "code": ("Code", "Código"),
    "test": ("Test", "Pruebas"),
    "build": ("Build", "Construcción"),
    "documentation": ("Documentation", "Documentación"),
    "infrastructure": ("Infrastructure", "Infraestructura"),
    "versioning": ("Versioning", "Versionado"),
}
TYPE_ALIASES = {
    "architecture": "architectural",
    "arquitectura": "architectural",
    "diseno": "design",
    "codigo": "code",
    "testing": "test",
    "pruebas": "test",
    "documentacion": "documentation",
    "docs": "documentation",
    "infraestructura": "infrastructure",
    "requisitos": "requirements",
}
QUADRANTS = ("reckless-deliberate", "prudent-deliberate", "reckless-inadvertent", "prudent-inadvertent")
QUADRANT_ALIASES = {
    "deliberate-reckless": "reckless-deliberate",
    "deliberate-prudent": "prudent-deliberate",
    "inadvertent-reckless": "reckless-inadvertent",
    "inadvertent-prudent": "prudent-inadvertent",
}
STATUSES = ("open", "in-progress", "repaid", "accepted")
STATUS_LABELS = {
    "open": ("Open", "Abierta"),
    "in-progress": ("In progress", "En curso"),
    "repaid": ("Repaid", "Pagada"),
    "accepted": ("Accepted", "Aceptada"),
}
STATUS_ALIASES = {
    "abierta": "open",
    "en-curso": "in-progress",
    "doing": "in-progress",
    "paid": "repaid",
    "closed": "repaid",
    "pagada": "repaid",
    "aceptada": "accepted",
    "wont-fix": "accepted",
}
TEMPLATE_FIELDS = ("name", "description", "consequences", "remediation", "assignee")

SUMMARY_MARKER = "<!-- debt-summary -->"
REGISTER_MARKER = "<!-- debt-register -->"
QUADRANT_MARKER = "<!-- debt-quadrant -->"
ITEMS_MARKER = "<!-- debt-items -->"
MARKERS = (SUMMARY_MARKER, REGISTER_MARKER, QUADRANT_MARKER, ITEMS_MARKER)
SOURCES = ("items",)


class TechDebtRegisterFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the tech-debt-register doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("system", "Sistema", "System", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    system: Optional[str] = Field(None, description="System or portfolio whose debt the register records")
    unit: str = Field("person-days", min_length=1, description="Unit of principal and interest")
    period: str = Field("month", min_length=1, description="Period over which interest accrues")
    version: Optional[str] = Field(None, description="Version of the document")
    status: Optional[str] = Field(None, description="Draft, reviewed or baselined")
    owner: Optional[str] = Field(None, description="Architect accountable for the register")


def normalize_type(value: Any) -> Optional[str]:
    word = t.key(value)
    if word.endswith("-debt"):
        word = word[: -len("-debt")]
    word = TYPE_ALIASES.get(word, word)
    return word if word in TYPES else None


def normalize_quadrant(value: Any) -> Optional[str]:
    word = t.key(value).replace("/", "-").replace(",", "")
    word = QUADRANT_ALIASES.get(word, word)
    return word if word in QUADRANTS else None


def normalize_status(value: Any) -> Optional[str]:
    word = t.key(value) or "open"
    word = STATUS_ALIASES.get(word, word)
    return word if word in STATUSES else None


def _label(table: Dict[str, Tuple[str, str]], value: Optional[str], raw: Any, language: str) -> str:
    if value is None:
        return t.text(raw)
    return table[value][1] if t.spanish(language) else table[value][0]


def _number(value: Any) -> str:
    number = t.decimal(value)
    if number is None:
        return ""
    return f"{number:g}"


def _units(frontmatter: Any) -> Tuple[str, str]:
    return (
        t.text(getattr(frontmatter, "unit", None)) or "person-days",
        t.text(getattr(frontmatter, "period", None)) or "month",
    )


def _ranked(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Open debt first, then by interest and principal, highest first."""
    def rank(row: Dict[str, Any]) -> Tuple[int, float, float, str]:
        closed = normalize_status(row.get("status")) in ("repaid", "accepted")
        return (
            1 if closed else 0,
            -(t.decimal(row.get("interest")) or 0.0),
            -(t.decimal(row.get("principal")) or 0.0),
            t.key(row.get("id")),
        )

    return sorted(rows, key=rank)


def build_summary(rows: Sequence[Dict[str, Any]], frontmatter: Any, language: str) -> str:
    """Open principal and interest per debt type."""
    unit, period = _units(frontmatter)
    open_rows = [row for row in rows if normalize_status(row.get("status")) in ("open", "in-progress")]
    totals: Dict[str, List[float]] = {}
    for row in open_rows:
        kind = normalize_type(row.get("type")) or t.text(row.get("type")) or "—"
        entry = totals.setdefault(kind, [0, 0.0, 0.0])
        entry[0] += 1
        entry[1] += t.decimal(row.get("principal")) or 0.0
        entry[2] += t.decimal(row.get("interest")) or 0.0
    order = [kind for kind in TYPES if kind in totals] + sorted(kind for kind in totals if kind not in TYPES)
    body = [
        [
            _label(TYPE_LABELS, kind if kind in TYPES else None, kind, language),
            str(int(totals[kind][0])),
            f"{totals[kind][1]:g}",
            f"{totals[kind][2]:g}",
        ]
        for kind in order
    ]
    body.append(
        [
            f"**{t.pick(language, 'Total', 'Total')}**",
            f"**{len(open_rows)}**",
            f"**{sum(entry[1] for entry in totals.values()):g}**",
            f"**{sum(entry[2] for entry in totals.values()):g}**",
        ]
    )
    return t.table(
        [
            t.pick(language, "Debt type", "Tipo de deuda"),
            t.pick(language, "Open items", "Partidas abiertas"),
            t.pick(language, f"Principal ({unit})", f"Principal ({unit})"),
            t.pick(language, f"Interest ({unit} per {period})", f"Interés ({unit} por {period})"),
        ],
        body,
        t.pick(language, "Open technical debt by type", "Deuda técnica abierta por tipo"),
        "tbl-debt-summary",
        aligns=["left", "right", "right", "right"],
    )


def build_register(rows: Sequence[Dict[str, Any]], frontmatter: Any, language: str) -> str:
    """Every item, ranked: id, name, type, principal, interest and status."""
    unit, period = _units(frontmatter)
    body = [
        [
            t.text(row.get("id")),
            t.text(row.get("name")),
            _label(TYPE_LABELS, normalize_type(row.get("type")), row.get("type"), language),
            _number(row.get("principal")),
            _number(row.get("interest")),
            _label(STATUS_LABELS, normalize_status(row.get("status")), row.get("status"), language),
        ]
        for row in _ranked(rows)
    ]
    return t.table(
        [
            "ID",
            t.pick(language, "Name", "Nombre"),
            t.pick(language, "Type", "Tipo"),
            t.pick(language, "Principal", "Principal"),
            t.pick(language, f"Interest per {period}", f"Interés por {period}"),
            t.pick(language, "Status", "Estado"),
        ],
        body,
        t.pick(
            language,
            f"Technical debt register (principal and interest in {unit})",
            f"Registro de deuda técnica (principal e interés en {unit})",
        ),
        "tbl-debt-register",
        aligns=["left", "left", "left", "right", "right", "left"],
    )


def build_quadrant(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """Fowler's quadrant as a 2 × 2 table of item ids."""
    cells: Dict[str, List[str]] = {quadrant: [] for quadrant in QUADRANTS}
    for row in rows:
        quadrant = normalize_quadrant(row.get("quadrant"))
        if quadrant:
            cells[quadrant].append(t.text(row.get("id")))
    if not any(cells.values()):
        return t.note(
            language,
            "No item has a quadrant yet: add a `quadrant` column (prudent-deliberate and so on).",
            "Ninguna partida tiene cuadrante: añade la columna `quadrant` (prudent-deliberate, etc.).",
        )
    spanish = t.spanish(language)
    return t.table(
        ["", "Imprudente" if spanish else "Reckless", "Prudente" if spanish else "Prudent"],
        [
            [
                f"**{'Deliberada' if spanish else 'Deliberate'}**",
                ", ".join(cells["reckless-deliberate"]),
                ", ".join(cells["prudent-deliberate"]),
            ],
            [
                f"**{'Inadvertida' if spanish else 'Inadvertent'}**",
                ", ".join(cells["reckless-inadvertent"]),
                ", ".join(cells["prudent-inadvertent"]),
            ],
        ],
        t.pick(language, "Technical debt quadrant (Fowler)", "Cuadrante de deuda técnica (Fowler)"),
        "tbl-debt-quadrant",
        blank=" ",
    )


def _adr(value: str) -> str:
    if not value:
        return ""
    return value if value.upper().startswith("ADR") else f"ADR {value}"


def build_items(rows: Sequence[Dict[str, Any]], frontmatter: Any, language: str) -> str:
    """One technical debt item template per item, in the order of the register."""
    unit, period = _units(frontmatter)
    spanish = t.spanish(language)
    labels = (
        {
            "name": "Nombre",
            "description": "Descripción",
            "consequences": "Consecuencias",
            "remediation": "Enfoque de remediación",
            "assignee": "Informante / responsable",
            "cost": "Principal / interés",
            "links": "Enlaces",
        }
        if spanish
        else {
            "name": "Name",
            "description": "Description",
            "consequences": "Consequences",
            "remediation": "Remediation approach",
            "assignee": "Reporter / assignee",
            "cost": "Principal / interest",
            "links": "Links",
        }
    )
    parts: List[str] = []
    for row in _ranked(rows):
        identifier = t.text(row.get("id"))
        reporter, assignee = t.text(row.get("reporter")), t.text(row.get("assignee"))
        people = assignee if reporter == assignee else " / ".join(part for part in (reporter, assignee) if part)
        principal, interest = _number(row.get("principal")), _number(row.get("interest"))
        cost = ""
        if principal or interest:
            per = t.pick(language, "per", "por")
            cost = f"{principal or '—'} {unit} / {interest or '—'} {unit} {per} {period}"
        links = ", ".join(
            part
            for part in (
                f"{t.pick(language, 'risk', 'riesgo')} {t.text(row.get('risk'))}" if t.text(row.get("risk")) else "",
                _adr(t.text(row.get("adr"))),
            )
            if part
        )
        body = [
            [labels["name"], t.text(row.get("name"))],
            [labels["description"], t.text(row.get("description"))],
            [labels["consequences"], t.text(row.get("consequences"))],
            [labels["remediation"], t.text(row.get("remediation"))],
            [labels["assignee"], people],
        ]
        if cost:
            body.append([labels["cost"], cost])
        if links:
            body.append([labels["links"], links])
        heading = f"## {identifier}: {t.text(row.get('name'))}" if t.text(row.get("name")) else f"## {identifier}"
        parts.append(
            heading
            + "\n\n"
            + t.table(
                [t.pick(language, "Field", "Campo"), t.pick(language, "Content", "Contenido")],
                body,
                t.pick(language, f"Technical debt item {identifier}", f"Partida de deuda técnica {identifier}"),
                f"tbl-debt-{t.key(identifier)}",
            )
        )
    return "\n\n".join(parts)


def expand_tech_debt_register(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the tech-debt-register markers with tables built from the data."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        rows = loaded.get("items") or []
        if not rows:
            empty = t.note(
                language,
                "No debt items declared: add `data.items` with id, name, description, consequences, "
                "remediation, assignee, type, principal and interest.",
                "No se han declarado partidas: añade `data.items` con id, name, description, consequences, "
                "remediation, assignee, type, principal e interest.",
            )
            return {marker: empty for marker in MARKERS}
        return {
            SUMMARY_MARKER: build_summary(rows, frontmatter, language),
            REGISTER_MARKER: build_register(rows, frontmatter, language),
            QUADRANT_MARKER: build_quadrant(rows, language),
            ITEMS_MARKER: build_items(rows, frontmatter, language),
        }

    return t.expand_markers(
        markdown=markdown,
        frontmatter=frontmatter,
        draft_path=draft_path,
        root=root,
        doc_type="tech-debt-register",
        markers=MARKERS,
        build=build,
        sources=SOURCES,
    )


def check_tech_debt_register(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate each item against the technical debt item template."""
    from docforge.data import DataError

    say = t.Reporter(report)
    try:
        rows = t.load_rows(ir.frontmatter, ir.source_file, root, "items") or []
    except DataError as error:
        say.error("td_data", str(error))
        return

    for row in rows:
        if not t.text(row.get("id")):
            say.error("td_id_missing", f"A debt item has no id: {row}")
    for identifier in t.duplicates(t.text(row.get("id")) for row in rows):
        say.error("td_duplicate", f"Debt item id '{identifier}' is declared more than once")

    for row in rows:
        identifier = t.text(row.get("id")) or "?"
        status = normalize_status(row.get("status"))
        if status is None:
            say.error(
                "td_status_invalid",
                f"Debt item {identifier} has status '{t.text(row.get('status'))}'; use {', '.join(STATUSES)}",
            )
        missing = [field for field in TEMPLATE_FIELDS if not t.text(row.get(field))]
        if "name" in missing:
            say.error("td_name_missing", f"Debt item {identifier} has no name")
        for field in ("description", "consequences", "remediation"):
            if field in missing:
                say.error(
                    "td_template_incomplete",
                    f"Debt item {identifier} has no {field}; the technical debt item template needs it",
                )
        if "assignee" in missing and status in ("open", "in-progress"):
            say.warning("td_assignee_missing", f"Open debt item {identifier} has no assignee to service it")
        raw_type = t.text(row.get("type"))
        if not raw_type:
            say.warning("td_type_missing", f"Debt item {identifier} has no type")
        elif normalize_type(raw_type) is None:
            say.warning(
                "td_type_unknown",
                f"Debt item {identifier} has type '{raw_type}', which is not one of {', '.join(TYPES)}",
            )
        raw_quadrant = t.text(row.get("quadrant"))
        quadrant = normalize_quadrant(raw_quadrant)
        if raw_quadrant and quadrant is None:
            say.error(
                "td_quadrant_invalid",
                f"Debt item {identifier} has quadrant '{raw_quadrant}'; use {', '.join(QUADRANTS)}",
            )
        if quadrant == "reckless-deliberate" and status in ("open", "in-progress"):
            say.warning(
                "td_reckless_deliberate",
                f"Debt item {identifier} was taken on deliberately and recklessly; record who accepted it and why",
            )
        for field in ("principal", "interest"):
            raw = t.text(row.get(field))
            number = t.decimal(raw)
            if not raw:
                if status in ("open", "in-progress"):
                    say.warning(
                        f"td_{field}_missing",
                        f"Open debt item {identifier} has no {field} estimate; the register ranks items by it",
                    )
            elif number is None or number < 0:
                say.error(f"td_{field}_invalid", f"Debt item {identifier} has {field} '{raw}'; use a number of zero or more")
        for field in ("found", "target"):
            raw_date = row.get(field)
            if t.text(raw_date) and t.iso_date(raw_date) is None:
                say.error("td_date_invalid", f"Debt item {identifier} has {field} '{t.text(raw_date)}'; use YYYY-MM-DD")
        found, target = t.iso_date(row.get("found")), t.iso_date(row.get("target"))
        if found and target and target < found:
            say.error("td_date_order", f"Debt item {identifier} has a target date before the date it was found")
        if status == "accepted" and not t.text(row.get("risk")) and not t.text(row.get("adr")):
            say.warning(
                "td_accepted_untracked",
                f"Debt item {identifier} is accepted without a risk or ADR that records the decision",
            )
