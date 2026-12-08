"""Value stream, doc type ``value-stream``.

The type describes one value stream as the TOGAF Series Guide *Value Streams*
(The Open Group, G178) and the *BIZBOK Guide* (Business Architecture Guild,
section 2.3) define it:

- the value stream has a name, a description, a triggering stakeholder and the
  value it delivers to that stakeholder;
- each stage has a name (two or three words), a description, its participating
  stakeholders, entrance criteria, exit criteria and the value item it adds; the
  stage table uses the guide's column headings (Value Stream Stage, Description,
  Participating Stakeholders, Entrance Criteria, Exit Criteria, Value Items);
- the business capabilities that enable each stage form the value stream to
  capability cross-mapping.

This is the business architecture value stream, not a Lean value stream map of
material and information flow with cycle times.

Rows live in ``data.stages``: ``id``, ``name``, ``description``,
``stakeholders``, ``entrance``, ``exit``, ``value_item`` and ``capabilities``
(a list, or text separated by commas or semicolons). The markers
``<!-- value-stream-diagram -->``, ``<!-- value-stream-stages -->`` and
``<!-- capability-cross-map -->`` become the diagram and the tables.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple

import yaml
from pydantic import BaseModel, ConfigDict, Field

from docforge.packs.architecture.cover import CoverField, CoverMetaMixin
from docforge.packs.architecture import tabular as t

DIAGRAM_MARKER = "<!-- value-stream-diagram -->"
STAGES_MARKER = "<!-- value-stream-stages -->"
CROSS_MAP_MARKER = "<!-- capability-cross-map -->"
MARKERS = (DIAGRAM_MARKER, STAGES_MARKER, CROSS_MAP_MARKER)
SOURCES = ("stages",)
MAX_STAGES = 8
MAX_NAME_WORDS = 4


class ValueStreamFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the value-stream doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("value_stream", "Flujo de valor", "Value stream", None),
        ("stakeholder", "Parte interesada desencadenante", "Triggering stakeholder", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    value_stream: str = Field(..., description="Name of the value stream, a verb and noun such as Acquire Product")
    stakeholder: Optional[str] = Field(None, description="The triggering stakeholder")
    value: Optional[str] = Field(None, description="The value the stream delivers, in the stakeholder's terms")
    version: Optional[str] = Field(None, description="Version of the document")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Business architect accountable for the value stream")


def _name(row: Dict[str, Any]) -> str:
    return t.text(row.get("name")) or t.text(row.get("id"))


def build_diagram(rows: Sequence[Dict[str, Any]], frontmatter: Any, language: str) -> str:
    """The value stream diagram: trigger, stages, value item and enabling capabilities."""
    spec: Dict[str, Any] = {
        "type": "value-stream",
        "id": "fig-value-stream",
        "title": t.text(getattr(frontmatter, "value_stream", None)) or t.pick(language, "Value stream", "Flujo de valor"),
    }
    stakeholder = t.text(getattr(frontmatter, "stakeholder", None))
    value = t.text(getattr(frontmatter, "value", None))
    if stakeholder:
        spec["trigger"] = stakeholder
    if value:
        spec["value_item"] = value
    if t.spanish(language):
        spec["trigger_heading"] = "Parte interesada desencadenante"
        spec["value_heading"] = "Valor entregado"
    stages: List[Dict[str, Any]] = []
    for row in rows:
        entry: Dict[str, Any] = {"id": t.text(row.get("id")), "label": _name(row)}
        stakeholders = t.items(row.get("stakeholders"))
        if stakeholders:
            entry["stakeholder"] = ", ".join(stakeholders)
        capabilities = list(t.items(row.get("capabilities")))
        if capabilities:
            entry["capabilities"] = capabilities
        stages.append(entry)
    spec["stages"] = stages
    body = yaml.safe_dump(spec, sort_keys=False, allow_unicode=True).rstrip()
    return f"```diagram\n{body}\n```"


def build_stages(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """The stage table with the guide's six headings."""
    headers = (
        [
            "Etapa del flujo de valor",
            "Descripción",
            "Partes interesadas participantes",
            "Criterios de entrada",
            "Criterios de salida",
            "Elementos de valor",
        ]
        if t.spanish(language)
        else [
            "Value Stream Stage",
            "Description",
            "Participating Stakeholders",
            "Entrance Criteria",
            "Exit Criteria",
            "Value Items",
        ]
    )
    body = [
        [
            f"**{_name(row)}**",
            t.text(row.get("description")),
            ", ".join(t.items(row.get("stakeholders"))),
            t.text(row.get("entrance")),
            t.text(row.get("exit")),
            t.text(row.get("value_item")),
        ]
        for row in rows
    ]
    return t.table(
        headers,
        body,
        t.pick(language, "Value stream stages", "Etapas del flujo de valor"),
        "tbl-value-stream-stages",
    )


def build_cross_map(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """Capabilities down the side, stages across the top, ● where a capability enables a stage."""
    capabilities: List[str] = []
    for row in rows:
        for capability in t.items(row.get("capabilities")):
            if t.key(capability) not in {t.key(item) for item in capabilities}:
                capabilities.append(capability)
    if not capabilities:
        return t.note(
            language,
            "No capabilities mapped yet: add a `capabilities` column to the stages.",
            "Aún no hay capacidades mapeadas: añade la columna `capabilities` a las etapas.",
        )
    enabled = {
        t.text(row.get("id")): {t.key(item) for item in t.items(row.get("capabilities"))} for row in rows
    }
    headers = [t.pick(language, "Business capability", "Capacidad de negocio")] + [_name(row) for row in rows]
    body = [
        [capability]
        + ["●" if t.key(capability) in enabled[t.text(row.get("id"))] else "" for row in rows]
        for capability in capabilities
    ]
    return t.table(
        headers,
        body,
        t.pick(language, "Value stream to capability cross-mapping", "Mapeo cruzado de flujo de valor y capacidades"),
        "tbl-capability-cross-map",
        aligns=["left"] + ["center"] * len(rows),
        blank=" ",
    )


def expand_value_stream(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the value-stream markers with the diagram and tables built from the data."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        rows = loaded.get("stages") or []
        if not rows:
            empty = t.note(
                language,
                "No stages declared: add `data.stages` with id, name, description, stakeholders, "
                "entrance, exit, value_item and capabilities.",
                "No se han declarado etapas: añade `data.stages` con id, name, description, stakeholders, "
                "entrance, exit, value_item y capabilities.",
            )
            return {marker: empty for marker in MARKERS}
        return {
            DIAGRAM_MARKER: build_diagram(rows, frontmatter, language),
            STAGES_MARKER: build_stages(rows, language),
            CROSS_MAP_MARKER: build_cross_map(rows, language),
        }

    return t.expand_markers(
        markdown=markdown,
        frontmatter=frontmatter,
        draft_path=draft_path,
        root=root,
        doc_type="value-stream",
        markers=MARKERS,
        build=build,
        sources=SOURCES,
    )


def check_value_stream(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the stages against the value stream stage template."""
    from docforge.data import DataError

    say = t.Reporter(report)
    try:
        rows = t.load_rows(ir.frontmatter, ir.source_file, root, "stages") or []
    except DataError as error:
        say.error("vs_data", str(error))
        return

    frontmatter = ir.frontmatter
    if not t.text(getattr(frontmatter, "stakeholder", None)):
        say.warning("vs_stakeholder_missing", "The value stream names no triggering stakeholder (stakeholder)")
    if not t.text(getattr(frontmatter, "value", None)):
        say.warning(
            "vs_value_missing",
            "The value stream states no value for its stakeholder (value); a value stream exists to deliver it",
        )
    if t.declared(frontmatter, "stages") and not rows:
        say.error("vs_no_stages", "data.stages declares no stage")
    for row in rows:
        if not t.text(row.get("id")):
            say.error("vs_stage_id_missing", f"A stage row has no id: {row}")
    for identifier in t.duplicates(t.text(row.get("id")) for row in rows):
        say.error("vs_stage_duplicate", f"Stage id '{identifier}' is declared more than once")
    if len(rows) > MAX_STAGES:
        say.warning(
            "vs_too_many_stages",
            f"The value stream has {len(rows)} stages; keep it to {MAX_STAGES} or fewer and decompose a "
            "stage into its own value stream",
        )
    for row in rows:
        identifier = t.text(row.get("id")) or "?"
        name = t.text(row.get("name"))
        if not name:
            say.error("vs_stage_name_missing", f"Stage {identifier} has no name")
        elif len(name.split()) > MAX_NAME_WORDS:
            say.warning(
                "vs_stage_name_long",
                f"Stage {identifier} is named '{name}'; a stage name is two or three words, an action and its object",
            )
        if not t.text(row.get("value_item")):
            say.error(
                "vs_value_item_missing",
                f"Stage {identifier} has no value item; every stage adds value to the stream",
            )
        for field, label in (("entrance", "entrance criteria"), ("exit", "exit criteria")):
            if not t.text(row.get(field)):
                say.warning(f"vs_{field}_missing", f"Stage {identifier} has no {label}")
        if not t.items(row.get("stakeholders")):
            say.warning("vs_stakeholders_missing", f"Stage {identifier} names no participating stakeholder")
        if not t.items(row.get("capabilities")):
            say.warning(
                "vs_stage_unenabled",
                f"Stage {identifier} maps to no business capability; the cross-mapping shows what enables each stage",
            )
