"""Low-level (detailed) design, doc type ``lld``.

The document follows IEEE Std 1016-2009, *IEEE Standard for Information
Technology - Systems Design - Software Design Descriptions*: the sections are
its design viewpoints, and each section hint names the viewpoint it documents.
The traceability table is computed from the requirements file declared in the
frontmatter, so the draft never carries a hand-copied matrix.
"""

from __future__ import annotations

import re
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
)

import yaml
from diagramforge import find_diagram_blocks
from pydantic import BaseModel, ConfigDict, Field, field_validator

from docforge.data import load_data
from docforge.models.document import ValidationIssue
from docforge.packs.architecture.adr_registry import get_known_adr_ids
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

LLD_STATUSES = ("draft", "review", "approved", "superseded")
LLD_STATUS_LABELS = {
    "draft": {"en": "Draft", "es": "Borrador"},
    "review": {"en": "In review", "es": "En revisión"},
    "approved": {"en": "Approved", "es": "Aprobado"},
    "superseded": {"en": "Superseded", "es": "Sustituido"},
}
TRACEABILITY_MARKER = "<!-- lld-traceability -->"
TRACEABILITY_TABLE_ID = "tbl-lld-traceability"

# Section ids of IEEE 1016's viewpoints, and the two sections this document type
# adds around them (the same ids the profile declares).
COMPOSITION_SECTION = "composition"
INTERACTION_SECTION = "interaction"


class LldFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the lld doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("system", "Sistema", "System", None),
        ("component", "Componente", "Component", None),
        ("version", "Versión", "Version", None),
        ("status_display", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
        ("sad", "SAD de referencia", "Referenced SAD", None),
    )

    model_config = ConfigDict(extra="forbid")

    system: Optional[str] = Field(None, description="System the component belongs to")
    component: Optional[str] = Field(
        None, description="Building block designed by this document"
    )
    version: Optional[str] = Field(None, description="Design version")
    status: Optional[str] = Field(
        None, description="Design status: draft, review, approved or superseded"
    )
    owner: Optional[str] = Field(None, description="Design owner")
    sad: Optional[str] = Field(
        None, description="Path to the software architecture document it belongs to"
    )
    requirements: Optional[str] = Field(
        None, description="Requirements file used for traceability, relative to the draft"
    )

    @field_validator("system", "component", "version", "owner", "sad", "requirements", mode="before")
    @classmethod
    def _as_text(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        return str(value)

    @field_validator("status", mode="before")
    @classmethod
    def _as_status(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("status")
    @classmethod
    def _known_status(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        if value not in LLD_STATUSES:
            valid = ", ".join(LLD_STATUSES)
            raise ValueError(f"Invalid status '{value}'. Must be one of: {valid}")
        return value

    @property
    def status_display(self) -> str:
        """The status with its document capitalisation, for covers and templates."""
        if not self.status:
            return ""
        language = "es" if str(getattr(self, "language", "") or "").lower().startswith("es") else "en"
        return LLD_STATUS_LABELS.get(self.status, {}).get(language, self.status)


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _spanish(language: Any) -> bool:
    return _text(language).lower().startswith("es")


def load_requirements(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]
) -> Optional[List[Dict[str, Any]]]:
    """The rows of the requirements file, or None when the draft declares none."""
    declared = _text(getattr(frontmatter, "requirements", ""))
    if not declared:
        return None
    if draft_path is None:
        from docforge.data import DataError

        raise DataError("data_missing", "'requirements' needs the draft path")
    rows = load_data(Path(draft_path), {"requirements": declared}, root)["requirements"]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        from docforge.data import DataError

        raise DataError("data_type", "data 'requirements' must be a list of rows")
    return rows


def _normalize_key(key: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(key).strip().lower()).strip("_")


def row_value(row: Mapping[str, Any], *names: str) -> str:
    """A cell of a requirement row, accepting ``design_element`` or ``Design element``."""
    normalized = {_normalize_key(key): value for key, value in row.items()}
    for name in names:
        key = _normalize_key(name)
        if key in normalized:
            return _text(normalized[key])
    return ""


def requirement_id(row: Mapping[str, Any]) -> str:
    return row_value(row, "id", "requirement_id", "requirement id")


def design_element(row: Mapping[str, Any]) -> str:
    return row_value(row, "design_element", "design element", "element")


def verification_test(row: Mapping[str, Any]) -> str:
    return row_value(row, "test", "verification", "verification test")


def _escape(value: Any) -> str:
    return _text(value).replace("|", "\\|").replace("\n", " ")


def _table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    aligns: Sequence[str],
    caption: str,
    caption_id: str,
) -> str:
    separators = {"left": ":---", "right": "---:", "center": ":---:"}
    lines = [
        "| " + " | ".join(_escape(header) for header in headers) + " |",
        "| " + " | ".join(separators[align] for align in aligns) + " |",
    ]
    lines.extend("| " + " | ".join(_escape(cell) for cell in row) + " |" for row in rows)
    lines.append("")
    lines.append(f": {caption} {{#{caption_id}}}")
    return "\n".join(lines)


def traceability_table(
    rows: Sequence[Mapping[str, Any]], language: str = "en"
) -> str:
    """The requirements traceability matrix, in file order."""
    spanish = _spanish(language)
    headers = (
        ["ID", "Requisito", "Elemento de diseño", "Prueba"]
        if spanish
        else ["ID", "Requirement", "Design element", "Test"]
    )
    body = [
        [
            requirement_id(row),
            row_value(row, "requirement", "description"),
            design_element(row),
            verification_test(row),
        ]
        for row in rows
    ]
    return _table(
        headers,
        body,
        ["left", "left", "left", "left"],
        "Matriz de trazabilidad" if spanish else "Requirements traceability matrix",
        TRACEABILITY_TABLE_ID,
    )


def expand_lld_traceability(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace ``<!-- lld-traceability -->`` with the requirements matrix."""
    if getattr(frontmatter, "doc_type", "") != "lld" or TRACEABILITY_MARKER not in markdown:
        return markdown
    from docforge.data import DataError
    from docforge.packs import PackError

    language = _text(getattr(frontmatter, "language", "")) or "en"
    try:
        rows = load_requirements(frontmatter, draft_path, root)
    except DataError as error:
        raise PackError(str(error)) from error
    if not rows:
        note = (
            "_No se han declarado requisitos: añade `requirements` con las columnas "
            "id, requirement, design_element y test._"
            if _spanish(language)
            else "_No requirements declared: add `requirements` with the columns "
            "id, requirement, design_element and test._"
        )
        return markdown.replace(TRACEABILITY_MARKER, note)
    return markdown.replace(TRACEABILITY_MARKER, traceability_table(rows, language))


_SECTION_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_CLOSING_FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*$")
_NUMBER_PREFIX = re.compile(r"^\d+(?:\.\d+)*\.?\s+")
_EXPLICIT_ID = re.compile(r"\{#([A-Za-z0-9_-]+)[^}]*\}")


def _heading_text(raw: str) -> Tuple[Optional[str], str]:
    """The explicit id of a heading and its visible title, without numbering."""
    match = _EXPLICIT_ID.search(raw)
    identifier = match.group(1) if match else None
    title = _EXPLICIT_ID.sub("", raw).strip()
    return identifier, _NUMBER_PREFIX.sub("", title).strip()


def section_text(markdown: str, section_id: str, titles: Iterable[str] = ()) -> Optional[str]:
    """The body of one section, found by ``{#sec-<id>}`` or by its exact title.

    Heading-like lines inside a fenced block are content, not headings: a YAML
    comment such as ``# white box`` at column 0 in a diagram neither starts nor
    ends a section.
    """
    lines = markdown.splitlines()
    wanted = [title.casefold() for title in titles]
    fence: Optional[str] = None
    level: Optional[int] = None
    body: List[str] = []
    for line in lines:
        if fence is not None:
            closing = _CLOSING_FENCE.match(line)
            if closing is not None and closing.group(1)[0] == fence:
                fence = None
            if level is not None:
                body.append(line)
            continue
        opening = _FENCE.match(line)
        if opening is not None:
            fence = opening.group(1)[0]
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


def check_lld(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate composition, interaction, traceability and ADR references."""
    from docforge.data import DataError

    def add(level: str, rule: str, message: str) -> None:
        report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            report.is_valid = False

    content = ir.markdown_content

    composition = section_text(content, COMPOSITION_SECTION, ("Composition", "Composición"))
    if "c4-component" not in diagram_types(composition or ""):
        add(
            "error",
            "lld_composition_missing",
            "The composition section needs a c4-component diagram of the building block",
        )

    interaction = section_text(content, INTERACTION_SECTION, ("Interaction", "Interacción"))
    if "sequence" not in diagram_types(interaction or ""):
        add(
            "warning",
            "lld_interaction_missing",
            "The interaction section has no sequence diagram; IEEE 1016 asks the "
            "interaction viewpoint for the behaviour of the key scenarios",
        )

    try:
        rows = load_requirements(ir.frontmatter, ir.source_file, root)
    except DataError as error:
        add("error", "lld_data", str(error))
        rows = None
    for row in rows or []:
        identifier = requirement_id(row) or "(no id)"
        missing = [
            label
            for label, value in (
                ("design element", design_element(row)),
                ("test", verification_test(row)),
            )
            if not value
        ]
        if missing:
            add(
                "warning",
                "lld_requirement_untraced",
                f"Requirement {identifier} has no {', '.join(missing)}",
            )

    references = re.findall(r"\bADR-(\d{1,4})\b", content)
    if references:
        draft_dir = Path(ir.source_file).parent if ir.source_file else None
        known = get_known_adr_ids(root, draft_dir)
        for digits in sorted(set(references), key=int):
            if int(digits) not in known:
                add(
                    "error",
                    "adr_reference_unknown",
                    f"Reference to unknown ADR: ADR-{int(digits):04d}",
                )


__all__ = [
    "LLD_STATUSES",
    "LldFields",
    "TRACEABILITY_MARKER",
    "check_lld",
    "design_element",
    "diagram_types",
    "expand_lld_traceability",
    "load_requirements",
    "requirement_id",
    "row_value",
    "section_text",
    "traceability_table",
    "verification_test",
]
