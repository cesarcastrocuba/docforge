"""Data architecture, doc type ``data-architecture``.

The model follows DAMA-DMBOK, 2nd Edition (revised 2024): data governance,
architecture, modelling, quality, metadata, master and reference data, security
and lifecycle. Each entity declares its domain, owner and steward, so the
catalog and the per-domain ownership table cannot disagree.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from docforge.data import number as format_number
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

CATALOG_MARKER = "<!-- data-catalog -->"
OWNERSHIP_MARKER = "<!-- data-ownership -->"
CATALOG_TABLE_ID = "tbl-data-catalog"
CLASSIFICATION_TABLE_ID = "tbl-data-classification"
OWNERSHIP_TABLE_ID = "tbl-data-ownership"

CLASSIFICATIONS = ("public", "internal", "confidential", "restricted")
CLASSIFICATION_LABELS = {
    "public": {"en": "Public", "es": "Público"},
    "internal": {"en": "Internal", "es": "Interno"},
    "confidential": {"en": "Confidential", "es": "Confidencial"},
    "restricted": {"en": "Restricted", "es": "Restringido"},
}


class DataArchitectureFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the data-architecture doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("organisation", "Organización", "Organisation", None),
        ("system", "Sistema", "System", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    organisation: Optional[str] = Field(None, description="Organisation the architecture covers")
    system: Optional[str] = Field(None, description="System the architecture covers")
    version: Optional[str] = Field(None, description="Document version")
    status: Optional[str] = Field(None, description="Document status")
    owner: Optional[str] = Field(None, description="Owner of the data architecture")

    @field_validator("organisation", "system", "version", "status", "owner", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        return None if value is None else str(value)

    @model_validator(mode="after")
    def _needs_a_subject(self) -> "DataArchitectureFields":
        if not (self.organisation or "").strip() and not (self.system or "").strip():
            raise ValueError("declare 'organisation' or 'system', the subject of the architecture")
        return self


@dataclass(frozen=True)
class Entity:
    """One row of the entity catalog."""

    entity: str
    domain: str
    owner: str
    steward: str
    classification: str
    system_of_record: str
    retention: str
    quality_dimensions: Tuple[str, ...]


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
    """The entity rows, or None when the draft declares no data file."""
    from docforge.data import DataError, load_data

    path = _declared(frontmatter, "entities")
    if path is None:
        return None
    if draft_path is None:
        raise DataError("data_missing", "'entities' needs the draft path")
    rows = load_data(Path(draft_path), {"entities": path}, root)["entities"]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", "data 'entities' must be a list of rows")
    return rows


def _items(value: Any) -> Tuple[str, ...]:
    """A list of short labels from a cell separated by commas or semicolons."""
    if value is None or value == "":
        return ()
    if isinstance(value, (list, tuple)):
        return tuple(str(item).strip() for item in value if str(item).strip())
    return tuple(
        item.strip() for item in str(value).replace(";", ",").split(",") if item.strip()
    )


def entities_from_rows(rows: Sequence[Mapping[str, Any]]) -> List[Entity]:
    """Turn raw rows into entities.

    A completely blank row is skipped, so a trailing line in a spreadsheet export is
    harmless. Any other row must name an entity: a header that says ``name`` instead
    of ``entity``, or a row with an owner and no entity, is a data error rather than
    a silently dropped entity.
    """
    from docforge.data import DataError

    entities: List[Entity] = []
    for number, row in enumerate(rows, start=1):
        entity = _text(row.get("entity"))
        if not entity:
            if all(not _text(value) for value in row.values()):
                continue
            raise DataError("data_type", f"data row {number} has no 'entity'")
        entities.append(
            Entity(
                entity=entity,
                domain=_text(row.get("domain")),
                owner=_text(row.get("owner")),
                steward=_text(row.get("steward")),
                classification=_text(row.get("classification")),
                system_of_record=_text(row.get("system_of_record")),
                retention=_text(row.get("retention")),
                quality_dimensions=_items(row.get("quality_dimensions")),
            )
        )
    return entities


def ordered_entities(entities: Sequence[Entity]) -> List[Entity]:
    """The entities in a stable order, independent of the data file's row order."""
    return sorted(entities, key=lambda item: (item.entity.casefold(), item.entity))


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


def classification_label(value: str, language: str = "en") -> str:
    """The localised name of a DAMA classification, or the raw value when unknown."""
    labels = CLASSIFICATION_LABELS.get(value.casefold())
    if labels is None:
        return value
    return labels["es" if _spanish(language) else "en"]


def build_data_catalog(entities: Sequence[Entity], language: str = "en") -> str:
    """The governance half of the entity catalog: entity, domain, owner and steward.

    The catalog is split in two so that no table carries eight columns: the PDF keeps
    its column widths readable and Word, which gives every column the same width,
    does not break labels in the middle of a word.
    """
    spanish = _spanish(language)
    headers = (
        ["Entidad", "Dominio", "Propietario", "Custodio"]
        if spanish
        else ["Entity", "Domain", "Owner", "Steward"]
    )
    body = [
        [
            item.entity,
            item.domain or "—",
            item.owner or "—",
            item.steward or "—",
        ]
        for item in ordered_entities(entities)
    ]
    return _table(
        headers,
        ["left", "left", "left", "left"],
        body,
        "Catálogo de entidades de datos" if spanish else "Data entity catalog",
        CATALOG_TABLE_ID,
    )


def build_data_classification(entities: Sequence[Entity], language: str = "en") -> str:
    """The security and lifecycle half of the catalog."""
    spanish = _spanish(language)
    headers = (
        [
            "Entidad",
            "Clasificación",
            "Sistema de registro",
            "Retención",
            "Dimensiones de calidad",
        ]
        if spanish
        else [
            "Entity",
            "Classification",
            "System of record",
            "Retention",
            "Quality dimensions",
        ]
    )
    body = [
        [
            item.entity,
            classification_label(item.classification, language) if item.classification else "—",
            item.system_of_record or "—",
            item.retention or "—",
            ", ".join(item.quality_dimensions) or "—",
        ]
        for item in ordered_entities(entities)
    ]
    return _table(
        headers,
        ["left"] * len(headers),
        body,
        "Clasificación y ciclo de vida de las entidades"
        if spanish
        else "Entity classification and lifecycle",
        CLASSIFICATION_TABLE_ID,
    )


def _grouped(entities: Sequence[Entity]) -> List[Tuple[str, List[Entity]]]:
    """Entities grouped by domain, domains in alphabetical order (first spelling wins)."""
    domains: Dict[str, List[Entity]] = {}
    for item in entities:
        key = item.domain.casefold() or "—"
        domains.setdefault(key, []).append(item)
    return sorted(domains.items(), key=lambda group: group[0])


def build_data_ownership(entities: Sequence[Entity], language: str = "en") -> str:
    """Entities per domain with their owners and stewards."""
    spanish = _spanish(language)
    headers = (
        ["Dominio", "Entidades", "Propietarios", "Custodios"]
        if spanish
        else ["Domain", "Entities", "Owners", "Stewards"]
    )
    body: List[List[str]] = []

    def unique(values: Sequence[str]) -> str:
        found = sorted({value for value in values if value}, key=str.casefold)
        return ", ".join(found) or "—"

    for _key, members in _grouped(entities):
        domain_label = min(
            (item.domain for item in members if item.domain),
            key=str.casefold,
            default="—",
        )
        body.append(
            [
                domain_label,
                format_number(len(members), 0, language),
                unique([item.owner for item in members]),
                unique([item.steward for item in members]),
            ]
        )
    body.append(
        [
            "**Total**",
            f"**{format_number(len(entities), 0, language)}**",
            "",
            "",
        ]
    )
    return _table(
        headers,
        ["left", "right", "left", "left"],
        body,
        "Entidades por dominio" if spanish else "Entities per domain",
        OWNERSHIP_TABLE_ID,
    )


def _no_data_note(language: str) -> str:
    return (
        "_No se han declarado entidades: añade `data.entities` con las columnas entity, "
        "domain, owner, steward, classification, system_of_record, retention y "
        "quality_dimensions._"
        if _spanish(language)
        else "_No entities declared: add `data.entities` with the columns entity, domain, "
        "owner, steward, classification, system_of_record, retention and quality_dimensions._"
    )


def expand_data_architecture_tables(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the data markers with tables computed from ``data.entities``."""
    if getattr(frontmatter, "doc_type", "") != "data-architecture":
        return markdown
    markers = (CATALOG_MARKER, OWNERSHIP_MARKER)
    if not any(marker in markdown for marker in markers):
        return markdown

    from docforge.data import DataError
    from docforge.packs import PackError

    language = _language(frontmatter)
    try:
        entities = entities_from_rows(load_rows(frontmatter, draft_path, root) or [])
    except DataError as error:
        raise PackError(str(error)) from error

    if entities:
        catalog = (
            build_data_catalog(entities, language)
            + "\n\n"
            + build_data_classification(entities, language)
        )
        tables = {
            CATALOG_MARKER: catalog,
            OWNERSHIP_MARKER: build_data_ownership(entities, language),
        }
    else:
        note = _no_data_note(language)
        tables = {marker: note for marker in markers}
    for marker, table in tables.items():
        markdown = markdown.replace(marker, table)
    return markdown


def check_data_architecture(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the data rules: owners, classifications and restricted retention."""
    from docforge.data import DataError
    from docforge.models.document import ValidationIssue

    def issue(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    try:
        entities = entities_from_rows(load_rows(ir.frontmatter, ir.source_file, root) or [])
    except DataError as error:
        issue("error", "data_catalog_unreadable", str(error))
        return

    for item in entities:
        if not item.owner:
            issue(
                "error",
                "data_entity_without_owner",
                f"Entity '{item.entity}' has no owner; every entity needs an accountable owner",
            )
        classification = item.classification.casefold()
        if classification not in CLASSIFICATIONS:
            shown = item.classification or "(none)"
            issue(
                "error",
                "data_unknown_classification",
                f"Entity '{item.entity}' has classification '{shown}'; use one of "
                f"{', '.join(CLASSIFICATIONS)}",
            )
        elif classification == "restricted" and not item.retention:
            issue(
                "warning",
                "data_restricted_without_retention",
                f"Restricted entity '{item.entity}' declares no retention period",
            )


__all__ = [
    "CATALOG_MARKER",
    "CLASSIFICATIONS",
    "CLASSIFICATION_TABLE_ID",
    "DataArchitectureFields",
    "Entity",
    "OWNERSHIP_MARKER",
    "build_data_catalog",
    "build_data_classification",
    "build_data_ownership",
    "check_data_architecture",
    "classification_label",
    "entities_from_rows",
    "expand_data_architecture_tables",
    "load_rows",
]
