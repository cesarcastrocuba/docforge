"""Technology standards, doc type ``tech-standards``.

The type keeps the enterprise's catalogue of approved standards, in the shape of
the TOGAF Standards Information Base (TOGAF 9.1, chapter 41.4, "Standards
Information Base"; the Architecture Repository of the TOGAF Standard, 10th
edition):

- each standard belongs to one of three classes: legal and regulatory
  obligations, industry standards and organizational standards;
- each standard is at one lifecycle stage: proposed, provisional (trial),
  standard (active), phasing-out (deprecated) or retired (obsolete);
- standards are classified by the TOGAF architecture domains (business, data,
  application and technology);
- standards are reviewed periodically, and the impact of a change of status on
  the landscape is assessed.

Rows live in ``data.standards``: ``id``, ``name``, ``domain``, ``category``
(the area within the domain, such as databases), ``class``, ``status``,
``version``, ``owner``, ``review`` (the next review date), ``replaced_by`` and
``rationale``. The markers ``<!-- standards-summary -->``,
``<!-- standards-catalog -->`` and ``<!-- standards-transitions -->`` become
tables.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.packs.architecture.cover import CoverField, CoverMetaMixin
from docforge.packs.architecture import tabular as t

DOMAINS = ("business", "data", "application", "technology")
DOMAIN_LABELS = {
    "business": ("Business", "Negocio"),
    "data": ("Data", "Datos"),
    "application": ("Application", "Aplicaciones"),
    "technology": ("Technology", "Tecnología"),
}
DOMAIN_ALIASES = {
    "negocio": "business",
    "datos": "data",
    "applications": "application",
    "aplicaciones": "application",
    "aplicacion": "application",
    "tecnologia": "technology",
    "infrastructure": "technology",
}
CLASSES = ("legal", "industry", "organizational")
CLASS_LABELS = {
    "legal": ("Legal and regulatory", "Legal y regulatoria"),
    "industry": ("Industry", "Industria"),
    "organizational": ("Organizational", "Organizativa"),
}
CLASS_ALIASES = {
    "regulatory": "legal",
    "legal-and-regulatory": "legal",
    "legal-regulatory": "legal",
    "regulatoria": "legal",
    "industria": "industry",
    "organisational": "organizational",
    "organization": "organizational",
    "organizativa": "organizational",
    "internal": "organizational",
}
STATUSES = ("proposed", "trial", "active", "deprecated", "obsolete")
STATUS_LABELS = {
    "proposed": ("Proposed", "Propuesto"),
    "trial": ("Provisional (trial)", "Provisional (prueba)"),
    "active": ("Standard (active)", "Estándar (activo)"),
    "deprecated": ("Phasing out (deprecated)", "En retirada (obsoleto en curso)"),
    "obsolete": ("Retired (obsolete)", "Retirado (obsoleto)"),
}
STATUS_ALIASES = {
    "provisional": "trial",
    "standard": "active",
    "phasing-out": "deprecated",
    "retired": "obsolete",
    "propuesto": "proposed",
    "prueba": "trial",
    "activo": "active",
    "en-retirada": "deprecated",
    "retirado": "obsolete",
}

SUMMARY_MARKER = "<!-- standards-summary -->"
CATALOG_MARKER = "<!-- standards-catalog -->"
TRANSITIONS_MARKER = "<!-- standards-transitions -->"
MARKERS = (SUMMARY_MARKER, CATALOG_MARKER, TRANSITIONS_MARKER)
SOURCES = ("standards",)


class TechStandardsFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the tech-standards doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("scope", "Alcance", "Scope", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
        ("review_date", "Próxima revisión", "Next review", None),
    )

    model_config = ConfigDict(extra="forbid")

    scope: Optional[str] = Field(None, description="Enterprise or segment the standards apply to")
    version: Optional[str] = Field(None, description="Version of the document")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Board or architect accountable for the standards")
    review_date: Optional[str] = Field(None, description="Date of the next review of the whole catalogue")

    @field_validator("review_date", mode="before")
    @classmethod
    def _date(cls, value: Any) -> Optional[str]:
        return t.date_field(value)


def normalize_domain(value: Any) -> Optional[str]:
    word = t.key(value)
    word = DOMAIN_ALIASES.get(word, word)
    return word if word in DOMAINS else None


def normalize_class(value: Any) -> Optional[str]:
    word = t.key(value)
    word = CLASS_ALIASES.get(word, word)
    return word if word in CLASSES else None


def normalize_status(value: Any) -> Optional[str]:
    word = t.key(value)
    word = STATUS_ALIASES.get(word, word)
    return word if word in STATUSES else None


def _label(table: Dict[str, Tuple[str, str]], value: Optional[str], raw: Any, language: str) -> str:
    if value is None:
        return t.text(raw)
    return table[value][1] if t.spanish(language) else table[value][0]


def _name(row: Dict[str, Any]) -> str:
    name = t.text(row.get("name")) or t.text(row.get("id"))
    version = t.text(row.get("version"))
    return f"{name} {version}" if version else name


def build_summary(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """How many standards each domain has at each lifecycle stage."""
    used = [status for status in STATUSES if any(normalize_status(row.get("status")) == status for row in rows)]
    body = []
    for domain in DOMAINS:
        members = [row for row in rows if normalize_domain(row.get("domain")) == domain]
        if not members:
            continue
        body.append(
            [DOMAIN_LABELS[domain][1 if t.spanish(language) else 0]]
            + [str(sum(1 for row in members if normalize_status(row.get("status")) == status)) for status in used]
        )
    short = {
        "proposed": ("Proposed", "Propuesto"),
        "trial": ("Trial", "Prueba"),
        "active": ("Active", "Activo"),
        "deprecated": ("Deprecated", "En retirada"),
        "obsolete": ("Obsolete", "Retirado"),
    }
    return t.table(
        [t.pick(language, "Domain", "Dominio")] + [short[status][1 if t.spanish(language) else 0] for status in used],
        body,
        t.pick(language, "Standards by domain and lifecycle stage", "Estándares por dominio y etapa del ciclo de vida"),
        "tbl-standards-summary",
        aligns=["left"] + ["right"] * len(used),
    )


def build_catalog(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """One table per domain: category, standard, class, status and next review."""
    parts: List[str] = []
    for domain in DOMAINS:
        members = [row for row in rows if normalize_domain(row.get("domain")) == domain]
        if not members:
            continue
        members.sort(key=lambda row: (t.key(row.get("category")), STATUSES.index(normalize_status(row.get("status")) or "proposed"), t.key(row.get("name"))))
        body = [
            [
                t.text(row.get("category")),
                f"**{_name(row)}**",
                _label(CLASS_LABELS, normalize_class(row.get("class")), row.get("class"), language),
                _label(STATUS_LABELS, normalize_status(row.get("status")), row.get("status"), language),
                t.iso_date(row.get("review")) or t.text(row.get("review")),
            ]
            for row in members
        ]
        domain_name = DOMAIN_LABELS[domain][1 if t.spanish(language) else 0]
        parts.append(
            t.table(
                [
                    t.pick(language, "Category", "Categoría"),
                    t.pick(language, "Standard", "Estándar"),
                    t.pick(language, "Class", "Clase"),
                    t.pick(language, "Status", "Estado"),
                    t.pick(language, "Next review", "Próxima revisión"),
                ],
                body,
                t.pick(language, f"{domain_name} standards", f"Estándares de {domain_name.lower()}"),
                f"tbl-standards-{domain}",
            )
        )
    return "\n\n".join(parts)


def build_transitions(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """Standards on their way out and what replaces them."""
    names = {t.key(row.get("id")): _name(row) for row in rows}
    leaving = [row for row in rows if normalize_status(row.get("status")) in ("deprecated", "obsolete")]
    if not leaving:
        return t.note(
            language,
            "No standard is being phased out or retired.",
            "Ningún estándar está en retirada ni retirado.",
        )
    body = [
        [
            f"**{_name(row)}**",
            _label(STATUS_LABELS, normalize_status(row.get("status")), row.get("status"), language),
            ", ".join(names.get(t.key(item), item) for item in t.items(row.get("replaced_by"))),
            t.text(row.get("rationale")),
        ]
        for row in leaving
    ]
    return t.table(
        [
            t.pick(language, "Standard", "Estándar"),
            t.pick(language, "Status", "Estado"),
            t.pick(language, "Replaced by", "Sustituido por"),
            t.pick(language, "Rationale", "Justificación"),
        ],
        body,
        t.pick(language, "Standards being phased out or retired", "Estándares en retirada o retirados"),
        "tbl-standards-transitions",
    )


def expand_tech_standards(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the tech-standards markers with tables built from the data."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        rows = loaded.get("standards") or []
        if not rows:
            empty = t.note(
                language,
                "No standards declared: add `data.standards` with id, name, domain, class, status and review.",
                "No se han declarado estándares: añade `data.standards` con id, name, domain, class, status y review.",
            )
            return {marker: empty for marker in MARKERS}
        return {
            SUMMARY_MARKER: build_summary(rows, language),
            CATALOG_MARKER: build_catalog(rows, language),
            TRANSITIONS_MARKER: build_transitions(rows, language),
        }

    return t.expand_markers(
        markdown=markdown,
        frontmatter=frontmatter,
        draft_path=draft_path,
        root=root,
        doc_type="tech-standards",
        markers=MARKERS,
        build=build,
        sources=SOURCES,
    )


def check_tech_standards(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the catalogue against the Standards Information Base rules."""
    from docforge.data import DataError

    say = t.Reporter(report)
    try:
        rows = t.load_rows(ir.frontmatter, ir.source_file, root, "standards") or []
    except DataError as error:
        say.error("std_data", str(error))
        return

    for row in rows:
        if not t.text(row.get("id")):
            say.error("std_id_missing", f"A standard has no id: {row}")
    for identifier in t.duplicates(t.text(row.get("id")) for row in rows):
        say.error("std_duplicate", f"Standard id '{identifier}' is declared more than once")
    statuses = {t.key(row.get("id")): normalize_status(row.get("status")) for row in rows}
    today = t.iso_date(getattr(ir.frontmatter, "date", None))

    for row in rows:
        identifier = t.text(row.get("id")) or "?"
        if not t.text(row.get("name")):
            say.error("std_name_missing", f"Standard {identifier} has no name")
        raw_domain = t.text(row.get("domain"))
        if normalize_domain(raw_domain) is None:
            say.error(
                "std_domain_invalid",
                f"Standard {identifier} has domain '{raw_domain}'; use {', '.join(DOMAINS)}",
            )
        raw_class = t.text(row.get("class"))
        if not raw_class:
            say.warning("std_class_missing", f"Standard {identifier} has no class (legal, industry or organizational)")
        elif normalize_class(raw_class) is None:
            say.error(
                "std_class_invalid",
                f"Standard {identifier} has class '{raw_class}'; use legal, industry or organizational",
            )
        raw_status = t.text(row.get("status"))
        status = normalize_status(raw_status)
        if status is None:
            say.error(
                "std_status_invalid",
                f"Standard {identifier} has status '{raw_status}'; use {', '.join(STATUSES)}",
            )
        if status in ("trial", "active") and not t.text(row.get("owner")):
            say.warning("std_owner_missing", f"Standard {identifier} is {status} but has no owner")
        raw_review = row.get("review")
        review = t.iso_date(raw_review)
        if t.text(raw_review) and review is None:
            say.error("std_review_invalid", f"Standard {identifier} has review '{t.text(raw_review)}'; use YYYY-MM-DD")
        if status in ("trial", "active", "deprecated"):
            if not t.text(raw_review):
                say.warning(
                    "std_review_missing",
                    f"Standard {identifier} has no review date; TOGAF asks that standards are reviewed periodically",
                )
            elif review and today and review < today:
                say.warning("std_review_overdue", f"Standard {identifier} was due for review on {review}")
        replacements = t.items(row.get("replaced_by"))
        if status == "deprecated" and not replacements:
            say.warning(
                "std_replacement_missing",
                f"Standard {identifier} is being phased out without a replacement for new deployments",
            )
        if replacements and status not in ("deprecated", "obsolete"):
            say.warning(
                "std_replacement_unused",
                f"Standard {identifier} is {status} but names a replacement; set it to deprecated or remove replaced_by",
            )
        for replacement in replacements:
            target = t.key(replacement)
            if target not in statuses:
                say.error(
                    "std_replacement_unknown",
                    f"Standard {identifier} is replaced by '{replacement}', which is not in the catalogue",
                )
            elif target == t.key(identifier):
                say.error("std_replacement_self", f"Standard {identifier} replaces itself")
            elif statuses[target] in ("deprecated", "obsolete"):
                say.error(
                    "std_replacement_retiring",
                    f"Standard {identifier} is replaced by {replacement}, which is itself being retired",
                )
        if status == "trial" and not t.text(row.get("rationale")):
            say.warning(
                "std_trial_unscoped",
                f"Standard {identifier} is provisional; state the pilot it may be used in (rationale)",
            )
