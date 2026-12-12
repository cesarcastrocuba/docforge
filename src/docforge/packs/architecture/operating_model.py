"""Operating model, doc type ``operating-model``.

The type describes how an organization (or one unit of it) delivers its value
proposition today and how it will deliver it in the target state, on the
Operating Model Canvas of Andrew Campbell, Mikel Gutierrez and Mark Lancelott
(*Operating Model Canvas*, Van Haren, 2017). The canvas starts from the value
proposition and has six areas, remembered as POLISM:

- **Processes**: the work, organised as value delivery chains;
- **Organisation**: the people who do the work, their structure, roles and
  decision rights;
- **Locations**: where the work is done and the buildings and assets it needs;
- **Information**: the information systems and data that support the work;
- **Suppliers**: who supplies the inputs and the relationships with them;
- **Management system**: planning, budgeting, performance management, risk
  and governance.

The operating model type of Jeanne Ross, Peter Weill and David Robertson
(*Enterprise Architecture as Strategy*, Harvard Business School Press, 2006)
states the levels of business process integration and standardization the
enterprise needs: diversification (low, low), coordination (high integration,
low standardization), replication (low integration, high standardization) and
unification (high, high).

Canvas elements live in ``data.elements``: ``area``, ``name``, ``current``,
``target`` and ``owner``. The markers ``<!-- operating-model-type -->``,
``<!-- operating-model-canvas -->`` and ``<!-- operating-model-changes -->``
are generated.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar, Dict, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from docforge.packs.architecture import tabular as t
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin

AREAS = ("processes", "organisation", "locations", "information", "suppliers", "management-system")
AREA_LABELS = {
    "processes": ("Processes", "Procesos"),
    "organisation": ("Organisation", "Organización"),
    "locations": ("Locations", "Ubicaciones"),
    "information": ("Information", "Información"),
    "suppliers": ("Suppliers", "Proveedores"),
    "management-system": ("Management system", "Sistema de gestión"),
}
AREA_SCOPE = {
    "processes": ("The work, as value delivery chains", "El trabajo, como cadenas de entrega de valor"),
    "organisation": ("Who does the work: structure, roles and decision rights", "Quién hace el trabajo: estructura, roles y derechos de decisión"),
    "locations": ("Where the work is done, and the assets it needs", "Dónde se hace el trabajo y los activos que necesita"),
    "information": ("Information systems and data that support the work", "Sistemas de información y datos que apoyan el trabajo"),
    "suppliers": ("Who supplies the inputs, and the relationships with them", "Quién aporta los insumos y la relación con ellos"),
    "management-system": ("Planning, budgeting, performance, risk and governance", "Planificación, presupuesto, desempeño, riesgo y gobierno"),
}
AREA_ALIASES = {
    "process": "processes",
    "procesos": "processes",
    "organization": "organisation",
    "organizacion": "organisation",
    "people": "organisation",
    "location": "locations",
    "ubicaciones": "locations",
    "informacion": "information",
    "systems": "information",
    "supplier": "suppliers",
    "proveedores": "suppliers",
    "management": "management-system",
    "sistema-de-gestion": "management-system",
}
MODELS = ("diversification", "coordination", "replication", "unification")
# (integration, standardization) of each operating model, after Ross, Weill and Robertson.
MODEL_LEVELS = {
    "diversification": ("low", "low"),
    "coordination": ("high", "low"),
    "replication": ("low", "high"),
    "unification": ("high", "high"),
}
MODEL_LABELS = {
    "diversification": ("Diversification", "Diversificación"),
    "coordination": ("Coordination", "Coordinación"),
    "replication": ("Replication", "Replicación"),
    "unification": ("Unification", "Unificación"),
}
MODEL_ALIASES = {
    "diversificacion": "diversification",
    "coordinacion": "coordination",
    "replicacion": "replication",
    "unificacion": "unification",
}
LEVEL_ALIASES = {"alta": "high", "alto": "high", "baja": "low", "bajo": "low"}

TYPE_MARKER = "<!-- operating-model-type -->"
CANVAS_MARKER = "<!-- operating-model-canvas -->"
CHANGES_MARKER = "<!-- operating-model-changes -->"
MARKERS = (TYPE_MARKER, CANVAS_MARKER, CHANGES_MARKER)
SOURCES = ("elements",)


def normalize_area(value: Any) -> Optional[str]:
    word = t.key(value)
    word = AREA_ALIASES.get(word, word)
    return word if word in AREAS else None


def normalize_model(value: Any) -> Optional[str]:
    word = t.key(value)
    word = MODEL_ALIASES.get(word, word)
    return word if word in MODELS else None


def _level(value: Any) -> Optional[str]:
    word = t.key(value)
    word = LEVEL_ALIASES.get(word, word)
    return word if word in ("high", "low") else None


class OperatingModelFields(CoverMetaMixin, BaseModel):
    """Extra frontmatter accepted by the operating-model doc type."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = (
        ("organization", "Organización", "Organization", None),
        ("horizon", "Horizonte", "Target horizon", None),
        ("version", "Versión", "Version", None),
        ("status", "Estado", "Status", None),
        ("owner", "Responsable", "Owner", None),
    )

    model_config = ConfigDict(extra="forbid")

    organization: Optional[str] = Field(None, description="Enterprise, business unit or function the model describes")
    value_proposition: Optional[str] = Field(None, description="What the organization offers to whom: the top of the canvas")
    horizon: Optional[str] = Field(None, description="When the target operating model should be in place")
    operating_model: Optional[str] = Field(None, description="diversification, coordination, replication or unification")
    integration: Optional[str] = Field(None, description="Business process integration needed: high or low")
    standardization: Optional[str] = Field(None, description="Business process standardization needed: high or low")
    version: Optional[str] = Field(None, description="Version of the document")
    status: Optional[str] = Field(None, description="Draft, reviewed or approved")
    owner: Optional[str] = Field(None, description="Executive accountable for the operating model")

    @field_validator("operating_model", mode="before")
    @classmethod
    def _model(cls, value: Any) -> Optional[str]:
        if value is None or t.text(value) == "":
            return None
        model = normalize_model(value)
        if model is None:
            raise ValueError(f"use {', '.join(MODELS)}")
        return model

    @field_validator("integration", "standardization", mode="before")
    @classmethod
    def _levels(cls, value: Any) -> Optional[str]:
        if value is None or t.text(value) == "":
            return None
        level = _level(value)
        if level is None:
            raise ValueError("use high or low")
        return level

    @model_validator(mode="after")
    def _consistent(self):
        if self.operating_model:
            integration, standardization = MODEL_LEVELS[self.operating_model]
            if self.integration and self.integration != integration:
                raise ValueError(f"{self.operating_model} means {integration} integration, not {self.integration}")
            if self.standardization and self.standardization != standardization:
                raise ValueError(
                    f"{self.operating_model} means {standardization} standardization, not {self.standardization}"
                )
        return self


def _area_label(area: str, language: str) -> str:
    return AREA_LABELS[area][1 if t.spanish(language) else 0]


def _model_of(frontmatter: Any) -> Optional[str]:
    model = getattr(frontmatter, "operating_model", None)
    if model:
        return model
    levels = (getattr(frontmatter, "integration", None), getattr(frontmatter, "standardization", None))
    return next((name for name, pair in MODEL_LEVELS.items() if pair == levels), None)


def build_type(frontmatter: Any, language: str) -> str:
    """The two-by-two of Ross, Weill and Robertson with the chosen model in bold."""
    chosen = _model_of(frontmatter)

    def cell(model: str) -> str:
        name = MODEL_LABELS[model][1 if t.spanish(language) else 0]
        return f"**{name}** ({t.pick(language, 'chosen', 'elegido')})" if model == chosen else name

    high, low = t.pick(language, "High", "Alta"), t.pick(language, "Low", "Baja")
    table = t.table(
        [
            t.pick(language, "Integration", "Integración"),
            t.pick(language, "Low standardization", "Estandarización baja"),
            t.pick(language, "High standardization", "Estandarización alta"),
        ],
        [
            [f"{high} {t.pick(language, 'integration', 'integración')}", cell("coordination"), cell("unification")],
            [f"{low} {t.pick(language, 'integration', 'integración')}", cell("diversification"), cell("replication")],
        ],
        t.pick(language, "Operating model type", "Tipo de modelo operativo"),
        "tbl-operating-model-type",
    )
    if chosen is None:
        table += "\n\n" + t.note(
            language,
            "No operating model chosen: set operating_model, or integration and standardization.",
            "No se ha elegido modelo operativo: indica operating_model, o integration y standardization.",
        )
    return table


def build_canvas(rows: Sequence[Dict[str, Any]], frontmatter: Any, language: str) -> str:
    """The canvas as a table: the value proposition, then each POLISM area and its elements."""
    body = []
    proposition = t.text(getattr(frontmatter, "value_proposition", None))
    if proposition:
        body.append([f"**{t.pick(language, 'Value proposition', 'Propuesta de valor')}**", t.pick(language, "What is offered, to whom", "Qué se ofrece y a quién"), proposition])
    for area in AREAS:
        members = [row for row in rows if normalize_area(row.get("area")) == area]
        names = "; ".join(t.text(row.get("name")) for row in members if t.text(row.get("name")))
        body.append([f"**{_area_label(area, language)}**", AREA_SCOPE[area][1 if t.spanish(language) else 0], names])
    return t.table(
        [t.pick(language, "Area", "Área"), t.pick(language, "Covers", "Abarca"), t.pick(language, "Elements", "Elementos")],
        body,
        t.pick(language, "Operating Model Canvas", "Lienzo del modelo operativo"),
        "tbl-operating-model-canvas",
    )


def changed(row: Dict[str, Any]) -> bool:
    target = t.text(row.get("target"))
    return bool(target) and t.key(target) != t.key(row.get("current"))


def build_changes(rows: Sequence[Dict[str, Any]], language: str) -> str:
    """Every element whose target differs from today, area by area."""
    moving = [row for row in rows if changed(row)]
    if not moving:
        return t.note(language, "No element changes between the current and the target model.", "Ningún elemento cambia entre el modelo actual y el objetivo.")
    order = {area: index for index, area in enumerate(AREAS)}
    moving.sort(key=lambda row: order.get(normalize_area(row.get("area")) or "", len(AREAS)))
    body = [
        [
            _area_label(normalize_area(row.get("area")) or "", language) if normalize_area(row.get("area")) else t.text(row.get("area")),
            f"**{t.text(row.get('name'))}**",
            t.text(row.get("current")) or t.pick(language, "(none)", "(no existe)"),
            t.text(row.get("target")),
            t.text(row.get("owner")),
        ]
        for row in moving
    ]
    return t.table(
        [
            t.pick(language, "Area", "Área"),
            t.pick(language, "Element", "Elemento"),
            t.pick(language, "Current", "Actual"),
            t.pick(language, "Target", "Objetivo"),
            t.pick(language, "Owner", "Responsable"),
        ],
        body,
        t.pick(language, "From the current to the target operating model", "Del modelo operativo actual al objetivo"),
        "tbl-operating-model-changes",
    )


def expand_operating_model(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace the operating-model markers with tables built from the data."""

    def build(loaded: Dict[str, Optional[t.Rows]], language: str) -> Dict[str, str]:
        rows = loaded.get("elements") or []
        generated = {TYPE_MARKER: build_type(frontmatter, language)}
        if not rows:
            empty = t.note(
                language,
                "No canvas elements declared: add `data.elements` with area, name, current, target and owner.",
                "No se han declarado elementos del lienzo: añade `data.elements` con area, name, current, target y owner.",
            )
            generated.update({CANVAS_MARKER: empty, CHANGES_MARKER: empty})
            return generated
        generated[CANVAS_MARKER] = build_canvas(rows, frontmatter, language)
        generated[CHANGES_MARKER] = build_changes(rows, language)
        return generated

    return t.expand_markers(
        markdown=markdown,
        frontmatter=frontmatter,
        draft_path=draft_path,
        root=root,
        doc_type="operating-model",
        markers=MARKERS,
        build=build,
        sources=SOURCES,
    )


def check_operating_model(ir: Any, root: Optional[Path], report: Any) -> None:
    """Validate the canvas: every POLISM area, the value proposition, owned changes."""
    from docforge.data import DataError

    say = t.Reporter(report)
    front = ir.frontmatter
    if not t.text(getattr(front, "value_proposition", None)):
        say.warning("om_value_proposition_missing", "The canvas starts from the value proposition; set value_proposition")
    if _model_of(front) is None:
        say.warning(
            "om_type_missing",
            "No operating model type: set operating_model, or integration and standardization (Ross, Weill and Robertson)",
        )
    try:
        rows = t.load_rows(front, ir.source_file, root, "elements")
    except DataError as error:
        say.error("om_data", str(error))
        return
    if not rows:
        say.error("om_elements_missing", "No canvas elements: declare data.elements with area, name, current and target")
        return
    for row in rows:
        raw_area = t.text(row.get("area"))
        name = t.text(row.get("name"))
        if normalize_area(raw_area) is None:
            say.error(
                "om_area_invalid",
                f"Element '{name or '?'}' has area '{raw_area}'; use {', '.join(AREAS)} (POLISM)",
            )
        if not name:
            say.error("om_name_missing", f"An element in area '{raw_area}' has no name")
        if not t.text(row.get("current")) and not t.text(row.get("target")):
            say.error("om_state_missing", f"Element '{name or '?'}' has neither a current nor a target state")
        if changed(row) and not t.text(row.get("owner")):
            say.warning("om_change_unowned", f"Element '{name or '?'}' changes but has no owner for the change")
    for duplicate in t.duplicates(f"{normalize_area(row.get('area'))}/{t.text(row.get('name'))}" for row in rows if t.text(row.get("name"))):
        say.warning("om_duplicate", f"Element '{duplicate.split('/', 1)[1]}' appears twice in the same area")
    present = {normalize_area(row.get("area")) for row in rows}
    for area in AREAS:
        if area not in present:
            say.warning(
                "om_area_empty",
                f"The {AREA_LABELS[area][0].lower()} area of the canvas has no element; the canvas covers all six",
            )
    if not any(changed(row) for row in rows):
        say.warning("om_no_change", "No element changes between the current and the target model")
