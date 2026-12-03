"""Reference Architecture, doc type ``reference-arch``.

The document follows the TOGAF Standard, 10th Edition:
- Architecture Building Blocks (ABBs) belong to the Architecture Continuum,
  capturing architecture requirements and defining required technology-neutral
  functionality.
- Solution Building Blocks (SBBs) belong to the Solutions Continuum, defining
  how functionality is realised, naming specific products, protocols,
  specifications and physical components. Both continuums form the Enterprise
  Continuum.
- Reference architectures exist across all levels of the continuum (Foundation,
  Common Systems, Industry, and Organization-Specific architectures), providing
  reusable patterns and building blocks across solutions.
- Architecture domains: Business, Data, Application, Technology (TOGAF BDAT).
- Diagrams use the C4 model notation (c4-container or c4-component in the overview).

DocForge's choices:
- Building block lifecycle states: emerging, current, containment, retired.
- Reference architecture document status: draft, approved, deprecated.
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass
from pathlib import Path
from typing import (
    Any,
    ClassVar,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.diagrams import find_diagram_blocks
from docforge.models.document import ValidationIssue
from docforge.packs.architecture.adr_registry import get_known_adr_ids
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

DOMAINS = ("business", "data", "application", "technology")
DOMAIN_LABELS = {
    "business": {"en": "Business", "es": "Negocio"},
    "data": {"en": "Data", "es": "Datos"},
    "application": {"en": "Application", "es": "Aplicación"},
    "technology": {"en": "Technology", "es": "Tecnología"},
}

STATUSES = ("draft", "approved", "deprecated")
STATUS_LABELS = {
    "draft": {"en": "Draft", "es": "Borrador"},
    "approved": {"en": "Approved", "es": "Aprobado"},
    "deprecated": {"en": "Deprecated", "es": "Obsoleto"},
}

LIFECYCLES = ("emerging", "current", "containment", "retired")
LIFECYCLE_LABELS = {
    "emerging": {"en": "Emerging", "es": "Emergente"},
    "current": {"en": "Current", "es": "Actual"},
    "containment": {"en": "Containment", "es": "Contención"},
    "retired": {"en": "Retired", "es": "Retirado"},
}

KINDS = ("abb", "sbb")

REFERENCE_ABBS_MARKER = "<!-- reference-abbs -->"
REFERENCE_SBBS_MARKER = "<!-- reference-sbbs -->"
REFERENCE_COVERAGE_MARKER = "<!-- reference-coverage -->"

TBL_REFERENCE_ABBS = "tbl-reference-abbs"
TBL_REFERENCE_SBBS = "tbl-reference-sbbs"
TBL_REFERENCE_COVERAGE = "tbl-reference-coverage"

OVERVIEW_SECTION = "architecture_overview"
OVERVIEW_TITLES = (
    "Architecture Overview",
    "Visión General de la Arquitectura",
    "Visión general de la arquitectura",
)

_EXPLICIT_ID = re.compile(r"\{#([a-zA-Z0-9_:-]+)\}")
_NUMBER_PREFIX = re.compile(r"^\d+(?:\.\d+)*\.?\s+")
_SECTION_HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
_FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_FENCE_CLOSE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*$")


def _heading_text(raw: str) -> Tuple[Optional[str], str]:
    """The explicit id of a heading and its visible title, without numbering or closing hashes."""
    match = _EXPLICIT_ID.search(raw)
    identifier = match.group(1) if match else None
    title = _EXPLICIT_ID.sub("", raw).strip()
    return identifier, _NUMBER_PREFIX.sub("", title).strip()


def section_text(
    markdown: str, section_id: str, titles: Iterable[str] = ()
) -> Optional[str]:
    """The body of one section, found by ``{#sec-<id>}`` or by its exact title.

    Heading-like lines inside a fenced block are content, not headings.
    Fences can be indented up to 3 spaces and opening fence length is tracked.
    Headings can have closing hashes. Substrings of titles do not match.
    """
    lines = markdown.splitlines()
    wanted = [title.casefold() for title in titles]
    fence_char: Optional[str] = None
    fence_len: int = 0
    level: Optional[int] = None
    body: List[str] = []
    for line in lines:
        if fence_char is not None:
            closing = _FENCE_CLOSE.match(line)
            if (
                closing is not None
                and closing.group(1)[0] == fence_char
                and len(closing.group(1)) >= fence_len
            ):
                fence_char = None
                fence_len = 0
            if level is not None:
                body.append(line)
            continue
        opening = _FENCE_OPEN.match(line)
        if opening is not None:
            fence_char = opening.group(1)[0]
            fence_len = len(opening.group(1))
            if level is not None:
                body.append(line)
            continue
        match = _SECTION_HEADING.match(line)
        if match is not None:
            if level is None:
                identifier, title = _heading_text(match.group(2))
                if identifier == f"sec-{section_id}" or title.casefold() in wanted:
                    level = len(match.group(1))
                continue
            if len(match.group(1)) <= level:
                break
        if level is not None:
            body.append(line)
    return "\n".join(body) if level is not None else None


def diagram_types(markdown: str) -> List[str]:
    """The ``type:`` of every parseable diagram block in the text, in order."""
    types: List[str] = []
    for block in find_diagram_blocks(markdown):
        try:
            data = yaml.safe_load(block.source) or {}
        except yaml.YAMLError:
            continue
        if isinstance(data, dict) and data.get("type"):
            types.append(str(data["type"]).strip())
    return types


class ReferenceArchFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the reference-arch doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("name", "Nombre", "Name", None),
        ("domain_display", "Dominio", "Domain", None),
        ("version", "Versión", "Version", None),
        ("status_display", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
        ("review_date", "Fecha de revisión", "Review date", None),
    )

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., description="Name of the reference architecture")
    domain: Union[str, List[str]] = Field(
        ...,
        description="Architecture domain: business, data, application, technology, or a list",
    )
    version: Optional[str] = Field(
        None, description="Reference architecture version"
    )
    status: Optional[str] = Field(
        "draft",
        description="Reference architecture status: draft, approved, deprecated",
    )
    owner: Optional[str] = Field(
        None, description="Accountable owner or principal architect"
    )
    review_date: Optional[Union[str, datetime.date]] = Field(
        None,
        description="Date the reference architecture was last reviewed, YYYY-MM-DD",
    )

    @field_validator("name", "version", "owner", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator("status", mode="before")
    @classmethod
    def _as_status(cls, value: Any) -> Optional[str]:
        if value is None:
            return "draft"
        text = str(value).strip().lower()
        if text not in STATUSES:
            valid = ", ".join(STATUSES)
            raise ValueError(f"Invalid status '{value}'. Must be one of: {valid}")
        return text

    @field_validator("domain", mode="before")
    @classmethod
    def _validate_domain(cls, value: Any) -> Union[str, List[str]]:
        if value is None:
            raise ValueError("domain is required")
        if isinstance(value, str):
            parts = [p.strip().lower() for p in re.split(r"[,;]+", value) if p.strip()]
            if not parts:
                raise ValueError("domain cannot be empty")
            for part in parts:
                if part not in DOMAINS:
                    valid = ", ".join(DOMAINS)
                    raise ValueError(
                        f"Invalid domain '{part}'. Must be one of: {valid}"
                    )
            return parts[0] if len(parts) == 1 else parts
        if isinstance(value, (list, tuple)):
            parts = [str(p).strip().lower() for p in value if str(p).strip()]
            if not parts:
                raise ValueError("domain list cannot be empty")
            for part in parts:
                if part not in DOMAINS:
                    valid = ", ".join(DOMAINS)
                    raise ValueError(
                        f"Invalid domain '{part}'. Must be one of: {valid}"
                    )
            return parts
        raise ValueError(
            f"domain must be a string or list of strings, got {type(value).__name__}"
        )

    @field_validator("review_date", mode="before")
    @classmethod
    def _iso_date(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, (datetime.date, datetime.datetime)):
            return value.strftime("%Y-%m-%d")
        text = str(value).strip()
        if not text:
            return None
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", text):
            raise ValueError(f"review_date must be YYYY-MM-DD, got '{text}'")
        return text

    @property
    def status_display(self) -> str:
        """The status with its localized document capitalisation."""
        if not self.status:
            return ""
        lang = (
            "es"
            if str(getattr(self, "language", "") or "").lower().startswith("es")
            else "en"
        )
        return STATUS_LABELS.get(self.status, {}).get(lang, self.status.capitalize())

    @property
    def domain_display(self) -> str:
        """The domain(s) with localized labels."""
        lang = (
            "es"
            if str(getattr(self, "language", "") or "").lower().startswith("es")
            else "en"
        )
        domains = [self.domain] if isinstance(self.domain, str) else self.domain
        labels = [DOMAIN_LABELS.get(d, {}).get(lang, d.capitalize()) for d in domains]
        return ", ".join(labels)


@dataclass(frozen=True)
class BuildingBlock:
    """One Architecture Building Block (ABB) or Solution Building Block (SBB)."""

    id: str
    name: str
    kind: str  # "abb" or "sbb"
    domain: str  # "business", "data", "application", "technology"
    realises: Tuple[str, ...]  # for SBB: tuple of ABB ids it realises
    description: str
    standard: str = ""
    lifecycle: str = "current"
    owner: str = ""


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _escape(value: Any) -> str:
    return _text(value).replace("|", "\\|").replace("\n", " ")


def _spanish(language: Any) -> bool:
    return _text(language).lower().startswith("es")


def _language(frontmatter: Any) -> str:
    return "es" if _spanish(getattr(frontmatter, "language", "")) else "en"


def _declared(frontmatter: Any, name: str) -> Optional[str]:
    data = getattr(frontmatter, "data", None) or {}
    path = data.get(name) if isinstance(data, Mapping) else None
    return str(path) if path else None


def load_rows(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> Optional[List[Dict[str, Any]]]:
    """The building block rows, or None when no data file is declared."""
    from docforge.data import DataError, load_data

    path = _declared(frontmatter, "building_blocks")
    if path is None:
        return None
    if draft_path is None:
        raise DataError("data_missing", "'building_blocks' needs the draft path")
    rows = load_data(Path(draft_path), {"building_blocks": path}, root)[
        "building_blocks"
    ]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", "data 'building_blocks' must be a list of rows")
    return rows


def _split_ids(value: Any) -> Tuple[str, ...]:
    if value is None or value == "":
        return ()
    if isinstance(value, (list, tuple)):
        return tuple(str(item).strip() for item in value if str(item).strip())
    return tuple(
        part.strip() for part in re.split(r"[,;]+", str(value)) if part.strip()
    )


def building_blocks_from_rows(
    rows: Sequence[Mapping[str, Any]],
) -> List[BuildingBlock]:
    """Turn raw data rows into validated BuildingBlock instances."""
    from docforge.data import DataError

    blocks: List[BuildingBlock] = []
    for number, row in enumerate(rows, start=1):
        if all(not _text(v) for v in row.values()):
            continue

        raw_id = _text(row.get("id"))
        if not raw_id:
            raise DataError("data_type", f"data row {number} has no 'id'")

        name = _text(row.get("name"))
        if not name:
            raise DataError("data_type", f"data row {number} ({raw_id}) has no 'name'")

        kind = _text(row.get("kind")).lower()
        if kind not in KINDS:
            valid = ", ".join(KINDS)
            raise DataError(
                "data_type",
                f"data row {number} ({raw_id}) has invalid kind '{kind}'; must be one of: {valid}",
            )

        domain = _text(row.get("domain")).lower()
        if domain not in DOMAINS:
            valid = ", ".join(DOMAINS)
            raise DataError(
                "data_type",
                f"data row {number} ({raw_id}) has invalid domain '{domain}'; must be one of: {valid}",
            )

        description = _text(row.get("description"))
        if not description:
            raise DataError(
                "data_type", f"data row {number} ({raw_id}) has no 'description'"
            )

        owner = _text(row.get("owner"))
        if not owner:
            raise DataError("data_type", f"data row {number} ({raw_id}) has no 'owner'")

        raw_lifecycle = _text(row.get("lifecycle")).lower()
        if not raw_lifecycle:
            raise DataError(
                "data_type",
                f"data row {number} ({raw_id}) has no 'lifecycle'; lifecycle is required",
            )
        if raw_lifecycle not in LIFECYCLES:
            valid = ", ".join(LIFECYCLES)
            raise DataError(
                "data_type",
                f"data row {number} ({raw_id}) has invalid lifecycle '{raw_lifecycle}'; must be one of: {valid}",
            )
        lifecycle = raw_lifecycle

        realises = _split_ids(row.get("realises"))
        standard = _text(row.get("standard"))

        blocks.append(
            BuildingBlock(
                id=raw_id,
                name=name,
                kind=kind,
                domain=domain,
                realises=realises,
                description=description,
                standard=standard,
                lifecycle=lifecycle,
                owner=owner,
            )
        )
    return blocks


def _table(
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    aligns: Sequence[str],
    caption: str,
) -> str:
    separators = {"left": ":---", "right": "---:", "center": ":---:"}
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(separators[align] for align in aligns) + " |",
    ]
    lines.extend("| " + " | ".join(_escape(cell) for cell in row) + " |" for row in rows)
    lines.append(f"\n: {caption}\n")
    return "\n".join(lines)


def _domain_sort_key(domain: str) -> int:
    try:
        return DOMAINS.index(domain.lower())
    except ValueError:
        return len(DOMAINS)


def build_abbs_table(blocks: Sequence[BuildingBlock], language: str) -> str:
    """Generate Markdown table for <!-- reference-abbs -->."""
    is_es = _spanish(language)
    headers = (
        ["ID", "Dominio", "Nombre", "Descripción", "Responsable"]
        if is_es
        else ["ID", "Domain", "Name", "Description", "Owner"]
    )
    aligns = ["left", "left", "left", "left", "left"]
    caption = (
        "Bloques de construcción de arquitectura (ABB) por dominio {#tbl-reference-abbs}"
        if is_es
        else "Architecture building blocks (ABBs) by domain {#tbl-reference-abbs}"
    )

    abbs = [b for b in blocks if b.kind == "abb"]
    abbs.sort(key=lambda b: (_domain_sort_key(b.domain), b.id.casefold(), b.id))

    rows = [
        [
            b.id,
            DOMAIN_LABELS.get(b.domain, {}).get(language, b.domain.capitalize()),
            b.name,
            b.description,
            b.owner,
        ]
        for b in abbs
    ]
    return _table(headers, rows, aligns, caption)


def build_sbbs_table(blocks: Sequence[BuildingBlock], language: str) -> str:
    """Generate Markdown table for <!-- reference-sbbs -->."""
    is_es = _spanish(language)
    headers = (
        ["ID", "Nombre", "Realiza", "Estándar", "Ciclo de vida", "Responsable"]
        if is_es
        else ["ID", "Name", "Realises", "Standard", "Lifecycle", "Owner"]
    )
    aligns = ["left", "left", "left", "left", "left", "left"]
    caption = (
        "Bloques de construcción de soluciones (SBB) {#tbl-reference-sbbs}"
        if is_es
        else "Solution building blocks (SBBs) {#tbl-reference-sbbs}"
    )

    sbbs = [b for b in blocks if b.kind == "sbb"]
    sbbs.sort(key=lambda b: (b.id.casefold(), b.id))

    rows = [
        [
            b.id,
            b.name,
            ", ".join(b.realises) if b.realises else "—",
            b.standard or "—",
            LIFECYCLE_LABELS.get(b.lifecycle, {}).get(language, b.lifecycle.capitalize()),
            b.owner,
        ]
        for b in sbbs
    ]
    return _table(headers, rows, aligns, caption)


def build_coverage_table(blocks: Sequence[BuildingBlock], language: str) -> str:
    """Generate Markdown table for <!-- reference-coverage -->."""
    is_es = _spanish(language)
    headers = (
        ["ID de ABB", "Nombre de ABB", "Dominio", "SBB que lo realizan", "Cobertura"]
        if is_es
        else ["ABB ID", "ABB Name", "Domain", "Realising SBBs", "Coverage"]
    )
    aligns = ["left", "left", "left", "left", "left"]
    caption = (
        "Cobertura de ABB por bloques de construcción de soluciones {#tbl-reference-coverage}"
        if is_es
        else "ABB coverage by solution building blocks {#tbl-reference-coverage}"
    )

    abbs = [b for b in blocks if b.kind == "abb"]
    sbbs = [b for b in blocks if b.kind == "sbb"]

    # Deduplicate ABBs by casefolded ID
    seen_abbs: set[str] = set()
    unique_abbs = []
    for b in abbs:
        key = b.id.casefold()
        if key not in seen_abbs:
            seen_abbs.add(key)
            unique_abbs.append(b)

    unique_abbs.sort(key=lambda b: (_domain_sort_key(b.domain), b.id.casefold(), b.id))

    rows = []
    for abb in unique_abbs:
        realising = [
            s for s in sbbs if any(r.casefold() == abb.id.casefold() for r in s.realises)
        ]
        realising.sort(key=lambda s: (s.id.casefold(), s.id))

        if not realising:
            coverage = "Sin realizar" if is_es else "Unrealised"
            sbb_list = "Ninguno" if is_es else "None"
        elif all(s.lifecycle == "retired" for s in realising):
            coverage = "Solo retirado" if is_es else "Retired only"
            sbb_list = ", ".join(s.id for s in realising)
        elif any(s.lifecycle == "current" for s in realising):
            coverage = "Actual" if is_es else "Current"
            sbb_list = ", ".join(s.id for s in realising)
        else:
            coverage = (
                "Emergente / Contención" if is_es else "Emerging / Containment"
            )
            sbb_list = ", ".join(s.id for s in realising)

        rows.append(
            [
                abb.id,
                abb.name,
                DOMAIN_LABELS.get(abb.domain, {}).get(language, abb.domain.capitalize()),
                sbb_list,
                coverage,
            ]
        )
    return _table(headers, rows, aligns, caption)


def _no_abbs_note(language: str) -> str:
    return (
        "_No hay bloques de construcción de arquitectura registrados._"
        if _spanish(language)
        else "_No architecture building blocks recorded._"
    )


def _no_sbbs_note(language: str) -> str:
    return (
        "_No hay bloques de construcción de soluciones registrados._"
        if _spanish(language)
        else "_No solution building blocks recorded._"
    )


def _no_coverage_note(language: str) -> str:
    return (
        "_No hay cobertura de bloques de construcción registrada._"
        if _spanish(language)
        else "_No building block coverage recorded._"
    )


def expand_reference_arch_tables(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace reference markers with tables computed from ``data.building_blocks``."""
    if getattr(frontmatter, "doc_type", "") != "reference-arch":
        return markdown
    markers = (
        REFERENCE_ABBS_MARKER,
        REFERENCE_SBBS_MARKER,
        REFERENCE_COVERAGE_MARKER,
    )
    if not any(marker in markdown for marker in markers):
        return markdown

    from docforge.data import DataError
    from docforge.packs import PackError

    language = _language(frontmatter)
    try:
        raw_rows = load_rows(frontmatter, draft_path, root)
        blocks = building_blocks_from_rows(raw_rows or [])
    except DataError as error:
        raise PackError(str(error)) from error

    abbs = [b for b in blocks if b.kind == "abb"]
    sbbs = [b for b in blocks if b.kind == "sbb"]

    tables = {
        REFERENCE_ABBS_MARKER: (
            build_abbs_table(blocks, language) if abbs else _no_abbs_note(language)
        ),
        REFERENCE_SBBS_MARKER: (
            build_sbbs_table(blocks, language) if sbbs else _no_sbbs_note(language)
        ),
        REFERENCE_COVERAGE_MARKER: (
            build_coverage_table(blocks, language)
            if abbs
            else _no_coverage_note(language)
        ),
    }

    for marker, table in tables.items():
        markdown = markdown.replace(marker, table)
    return markdown


def check_reference_arch(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate building blocks, overview C4 diagram, and ADR citations."""
    from docforge.data import DataError

    def add(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    content = ir.markdown_content

    # 1. Overview C4 diagram check
    overview = section_text(content, OVERVIEW_SECTION, OVERVIEW_TITLES)
    diag_types = diagram_types(overview or "")
    if "c4-container" not in diag_types and "c4-component" not in diag_types:
        add(
            "error",
            "reference_overview_missing",
            "The architecture overview section needs a c4-container or c4-component diagram",
        )

    # 2. ADR citations check (sorted deterministically)
    references = re.findall(r"\bADR-(\d{1,4})\b", content)
    if references:
        draft_dir = ir.source_file.parent if ir.source_file else None
        known_ids = get_known_adr_ids(root, draft_dir)
        for ref_str in sorted(set(references), key=lambda s: int(s)):
            ref_id = int(ref_str)
            if ref_id not in known_ids:
                add(
                    "error",
                    "adr_reference_unknown",
                    f"Reference to unknown ADR: ADR-{ref_id:04d}",
                )

    # 3. Building blocks data checks
    path = _declared(ir.frontmatter, "building_blocks")
    if path is not None:
        try:
            raw_rows = load_rows(ir.frontmatter, ir.source_file, root)
            blocks = building_blocks_from_rows(raw_rows or [])
            if not blocks:
                add(
                    "warning",
                    "reference_data_empty",
                    "Building blocks data file contains no building blocks",
                )
                return
        except DataError as error:
            add("error", "reference_data", str(error))
            return
    else:
        return

    # Check duplicate id (case-insensitive, deduplicated)
    seen: Dict[str, str] = {}
    reported_dups: set[str] = set()
    for item in blocks:
        key = item.id.casefold()
        if key in seen:
            if key not in reported_dups:
                reported_dups.add(key)
                add(
                    "error",
                    "reference_duplicate_id",
                    f"Building block id '{item.id}' is declared more than once "
                    f"(also as '{seen[key]}'); ids are compared without regard to case",
                )
        else:
            seen[key] = item.id

    # Check realises constraints
    known_abbs = {b.id.casefold(): b.id for b in blocks if b.kind == "abb"}
    sbbs = [b for b in blocks if b.kind == "sbb"]
    for sbb in sbbs:
        if not sbb.realises:
            add(
                "warning",
                "reference_sbb_without_realises",
                f"Solution building block '{sbb.id}' does not declare which architecture building block(s) it realises ('realises' is empty)",
            )
        else:
            for target in sbb.realises:
                if target.casefold() not in known_abbs:
                    add(
                        "error",
                        "reference_unknown_abb",
                        f"Solution building block '{sbb.id}' realises unknown architecture building block '{target}'",
                    )

    for abb in [b for b in blocks if b.kind == "abb"]:
        if abb.realises:
            add(
                "warning",
                "reference_abb_with_realises",
                f"Architecture building block '{abb.id}' declares 'realises', but ABBs define required capabilities and cannot realise other blocks",
            )

    # Check unrealised ABBs and retired in use (deduplicate case-variant duplicate ABBs)
    seen_abbs: set[str] = set()
    unique_abbs = []
    for b in [b for b in blocks if b.kind == "abb"]:
        key = b.id.casefold()
        if key not in seen_abbs:
            seen_abbs.add(key)
            unique_abbs.append(b)

    for abb in unique_abbs:
        realising = [
            s for s in sbbs if any(r.casefold() == abb.id.casefold() for r in s.realises)
        ]
        if not realising:
            add(
                "warning",
                "reference_abb_unrealised",
                f"Architecture building block '{abb.id}' has no current solution building block realising it",
            )
        elif all(s.lifecycle == "retired" for s in realising):
            add(
                "warning",
                "reference_retired_in_use",
                f"Architecture building block '{abb.id}' is only realised by retired solution building block(s): "
                + ", ".join(s.id for s in realising),
            )
        elif not any(s.lifecycle == "current" for s in realising):
            add(
                "warning",
                "reference_abb_unrealised",
                f"Architecture building block '{abb.id}' has no current solution building block realising it",
            )
