"""Context maps in the notation of Domain-Driven Design.

A context map shows the bounded contexts of a domain and how their models relate
(Eric Evans, *Domain-Driven Design*, 2003, chapter 14). Each context is a box
coloured by its subdomain type: core, supporting or generic (Vaughn Vernon,
*Implementing Domain-Driven Design*, 2013, chapter 2). Each relationship is a
line from the upstream context to the downstream one, labelled with the
context-mapping patterns on each side, using the usual abbreviations: OHS (open
host service), PL (published language), ACL (anticorruption layer), CF
(conformist) and, for customer-supplier, Supplier and Customer. Partnership,
shared kernel and separate ways are symmetric: they are drawn without an arrow.

As for data flow diagrams, the grid and the automatic layout are the C4 ones:
the map becomes a C4 diagram with the same ids, is laid out once and is then
drawn with its own boxes and labels.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from docforge.diagrams.host import current_tokens
from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    CELL_W,
    DESCRIPTION_SIZE,
    LABEL_SIZE,
    MAX_LABEL_LINES,
    Scene,
    SceneBox,
    SceneText,
    TECHNOLOGY_SIZE,
    TEXT_PAD,
    place_line_labels,
    relation_lines,
    wrap_text,
)
from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    Diagram,
    DiagramError,
    Element,
    Relation,
    describe_validation_errors,
    diagram_caption,
)

CONTEXT_KINDS = ("core", "supporting", "generic")
KIND_TEXT = {
    "core": "Core subdomain",
    "supporting": "Supporting subdomain",
    "generic": "Generic subdomain",
}
PATTERNS = (
    "partnership",
    "shared-kernel",
    "customer-supplier",
    "conformist",
    "anticorruption-layer",
    "open-host-service",
    "published-language",
    "separate-ways",
    "big-ball-of-mud",
)
SYMMETRIC = ("partnership", "shared-kernel", "separate-ways")
SYMMETRIC_TEXT = {
    "partnership": "Partnership",
    "shared-kernel": "Shared kernel",
    "separate-ways": "Separate ways",
}
UPSTREAM_TAGS = {
    "open-host-service": "OHS",
    "published-language": "PL",
    "customer-supplier": "Supplier",
}
# The abbreviations of the context-mapping patterns, as context maps write them.
PATTERN_ALIASES = {
    "p": "partnership",
    "sk": "shared-kernel",
    "cs": "customer-supplier",
    "c/s": "customer-supplier",
    "cf": "conformist",
    "acl": "anticorruption-layer",
    "anti-corruption-layer": "anticorruption-layer",
    "ohs": "open-host-service",
    "pl": "published-language",
    "sw": "separate-ways",
    "bbom": "big-ball-of-mud",
}
DOWNSTREAM_TAGS = {
    "anticorruption-layer": "ACL",
    "conformist": "CF",
    "customer-supplier": "Customer",
}


class MapContext(BaseModel):
    """One bounded context on the map."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    name: str = Field(..., min_length=1)
    kind: Optional[Literal["core", "supporting", "generic"]] = None
    team: Optional[str] = None
    # A legacy area drawn as a big ball of mud: a dashed outline.
    legacy: bool = False
    at: Optional[List[int]] = Field(None, min_length=2, max_length=2)

    @field_validator("at")
    @classmethod
    def _non_negative(cls, value: Optional[List[int]]) -> Optional[List[int]]:
        if value is not None and any(coordinate < 0 for coordinate in value):
            raise ValueError("must be zero-based non-negative integers")
        return value


class MapRelationship(BaseModel):
    """How the model of one context relates to another's."""

    model_config = ConfigDict(extra="forbid")

    upstream: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    downstream: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    patterns: List[Literal[PATTERNS]] = Field(default_factory=list)  # type: ignore[valid-type]
    label: Optional[str] = None

    @field_validator("patterns", mode="before")
    @classmethod
    def _list_from_text(cls, value):
        if value is None:
            return []
        if isinstance(value, str):
            value = [item for item in value.replace(";", ",").split(",")]
        words = [str(item).strip().lower().replace(" ", "-").replace("_", "-") for item in value]
        return [PATTERN_ALIASES.get(word, word) for word in words if word]


class ContextMapDiagram(BaseModel):
    """A complete context map: its bounded contexts and their relationships."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["context-map"] = "context-map"
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    layout: Optional[Literal["grid", "auto"]] = None
    legend: Optional[Literal["auto", "none"]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    min_text: Optional[float] = Field(None, gt=0, le=40)
    contexts: List[MapContext] = Field(..., min_length=1)
    relationships: List[MapRelationship] = Field(default_factory=list)


CONTEXT_MAP_MODELS = {
    "": ContextMapDiagram,
    "contexts": MapContext,
    "relationships": MapRelationship,
}


def validate_context_map_data(data: Dict[str, object]) -> ContextMapDiagram:
    """Build the model from parsed YAML, with readable field errors."""
    try:
        return ContextMapDiagram.model_validate(data)
    except ValidationError as error:
        raise DiagramError(describe_validation_errors(error, CONTEXT_MAP_MODELS)) from error


def relationship_label(relationship: MapRelationship) -> str:
    """The line label: the pattern on each side, or the symmetric pattern's name."""
    if relationship.label:
        return relationship.label
    patterns = list(dict.fromkeys(relationship.patterns))
    symmetric = [SYMMETRIC_TEXT[item] for item in patterns if item in SYMMETRIC]
    upstream = [UPSTREAM_TAGS[item] for item in patterns if item in UPSTREAM_TAGS]
    downstream = [DOWNSTREAM_TAGS[item] for item in patterns if item in DOWNSTREAM_TAGS]
    parts: List[str] = list(symmetric)
    if upstream:
        parts.append("U: " + ", ".join(upstream))
    if downstream:
        parts.append("D: " + ", ".join(downstream))
    if "big-ball-of-mud" in patterns:
        parts.append("Big ball of mud")
    return " / ".join(parts) or "Upstream / downstream"


def is_symmetric(relationship: MapRelationship) -> bool:
    patterns = set(relationship.patterns)
    return bool(patterns) and patterns <= set(SYMMETRIC)


def to_c4_diagram(diagram: ContextMapDiagram) -> Diagram:
    """The same grid and lines as a C4 container diagram, so its layout is reused."""
    elements = [
        Element(
            id=context.id,
            kind="container",
            label=context.name,
            at=list(context.at) if context.at is not None else None,
        )
        for context in diagram.contexts
    ]
    relations = [
        Relation(
            **{
                "from": relationship.upstream,
                "to": relationship.downstream,
                "label": relationship_label(relationship),
            }
        )
        for relationship in diagram.relationships
    ]
    mapped = Diagram(
        type="c4-container",
        title=diagram.title,
        layout=diagram.layout,
        legend="none",
        elements=elements,
        relations=relations,
    )
    mapped._plain_boundaries = True
    return mapped


def from_c4_diagram(placed: Diagram, original: ContextMapDiagram) -> ContextMapDiagram:
    """Take the placed ``at`` values back onto the contexts."""
    positions = {element.id: element.at for element in placed.elements}
    contexts = [
        context.model_copy(
            update={
                "at": list(positions[context.id])
                if positions.get(context.id) is not None
                else context.at
            }
        )
        for context in original.contexts
    ]
    return original.model_copy(update={"contexts": contexts, "layout": "grid"})


def _colours(kind: Optional[str]) -> Tuple[str, str, str]:
    """Fill, stroke and text colour of a context, from the brand tokens."""
    tokens = current_tokens().diagram
    if kind == "core":
        fill = tokens["units"]["series1"]["fill"]
        return fill, fill, "#FFFFFF"
    if kind == "supporting":
        fill = tokens["units"]["series2"]["fill"]
        return fill, fill, "#FFFFFF"
    external = tokens["dataflow"]["external"]
    return external["fill"], external["stroke"], external["text"]


def _context_text(context: MapContext) -> Tuple[SceneText, ...]:
    width = CELL_W - 2 * TEXT_PAD
    lines = [
        SceneText(line, LABEL_SIZE, bold=True)
        for line in wrap_text(context.name, width, LABEL_SIZE)[:MAX_LABEL_LINES]
    ]
    if context.kind:
        lines.append(SceneText(f"[{KIND_TEXT[context.kind]}]", TECHNOLOGY_SIZE))
    if context.team:
        lines.extend(
            SceneText(line, DESCRIPTION_SIZE)
            for line in wrap_text(context.team, width, DESCRIPTION_SIZE)[:1]
        )
    return tuple(lines)


def build_context_map_scene(
    diagram: ContextMapDiagram,
    caption: bool = True,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Scene:
    """Draw the reused C4 scene with context boxes and pattern labels."""
    from docforge.diagrams.layout import build_scene

    mapped = to_c4_diagram(diagram)
    scene = build_scene(mapped, caption=False, region=region)
    contexts = {context.id: context for context in diagram.contexts}
    boxes = []
    for box in scene.boxes:
        context = contexts.get(box.id)
        if context is None:
            boxes.append(box)
            continue
        fill, stroke, text_color = _colours(context.kind)
        boxes.append(
            SceneBox(
                id=box.id,
                kind="context",
                x=box.x,
                y=box.y,
                w=box.w,
                h=box.h,
                fill=fill,
                stroke=stroke,
                text=_context_text(context),
                shape="round",
                stroke_width=1.5 if context.legacy else 1.0,
                text_color=text_color,
            )
        )
    scene.boxes = boxes
    box_rects = {box.id: (box.x, box.y, box.w, box.h) for box in scene.boxes}
    lines = relation_lines(mapped, boxes=box_rects)
    symmetric = {
        (relationship.upstream, relationship.downstream)
        for relationship in diagram.relationships
        if is_symmetric(relationship)
    }
    legacy = {context.id for context in diagram.contexts if context.legacy}
    lines = [
        replace(
            line,
            arrow="none" if (line.source, line.target) in symmetric else line.arrow,
            dashed=line.source in legacy or line.target in legacy,
        )
        for line in lines
    ]
    scene.lines = list(place_line_labels(lines, scene.frames, scene.boxes))
    if caption:
        scene.caption = diagram_caption(diagram)
        scene.height += CAPTION_HEIGHT
    from docforge.diagrams.legend import with_legend

    return with_legend(scene, diagram)


def place_context_map(
    diagram: ContextMapDiagram,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> ContextMapDiagram:
    """Place an automatic context map, ready to freeze by hand."""
    from docforge.diagrams.autolayout import place_diagram

    placed = place_diagram(to_c4_diagram(diagram), region=region)
    return from_c4_diagram(placed, diagram)


def check_context_map(
    diagram: ContextMapDiagram,
    *,
    region: Optional[Tuple[float, float]] = None,
):
    """Unknown or repeated contexts, self relations, missing and clashing patterns."""
    from docforge.diagrams.validate import check_diagram

    problems = []
    seen: Dict[str, int] = {}
    for context in diagram.contexts:
        seen[context.id] = seen.get(context.id, 0) + 1
    for identifier, count in seen.items():
        if count > 1:
            problems.append(_problem("diagram_duplicate_id", f"context '{identifier}' is declared {count} times"))
    pairs: Dict[Tuple[str, str], int] = {}
    for relationship in diagram.relationships:
        for side in (relationship.upstream, relationship.downstream):
            if side not in seen:
                problems.append(
                    _problem(
                        "diagram_unknown_element",
                        f"relationship '{relationship.upstream}' -> '{relationship.downstream}' "
                        f"names unknown context '{side}'",
                    )
                )
        if relationship.upstream == relationship.downstream:
            problems.append(
                _problem("diagram_context_map_rule", f"context '{relationship.upstream}' is related to itself")
            )
        pair = tuple(sorted((relationship.upstream, relationship.downstream)))
        pairs[pair] = pairs.get(pair, 0) + 1
        patterns = set(relationship.patterns)
        if not patterns and not relationship.label:
            problems.append(
                _problem(
                    "diagram_context_map_rule",
                    f"relationship '{relationship.upstream}' -> '{relationship.downstream}' "
                    "names no context-mapping pattern",
                )
            )
        if {"conformist", "anticorruption-layer"} <= patterns:
            problems.append(
                _problem(
                    "diagram_context_map_rule",
                    f"relationship '{relationship.upstream}' -> '{relationship.downstream}' is both "
                    "conformist and an anticorruption layer; the downstream side does one or the other",
                )
            )
    for (left, right), count in pairs.items():
        if count > 1:
            problems.append(
                _problem(
                    "diagram_context_map_rule",
                    f"contexts '{left}' and '{right}' are related {count} times; "
                    "list every pattern of the pair in one relationship",
                )
            )
    if any(problem.rule == "diagram_unknown_element" for problem in problems):
        return problems
    problems.extend(
        problem
        for problem in check_diagram(to_c4_diagram(diagram), region=region)
        if problem.severity == "error"
    )
    return problems


def context_map_visible_text(diagram: ContextMapDiagram) -> List[str]:
    texts: List[str] = []
    if diagram.title:
        texts.append(diagram.title)
    for context in diagram.contexts:
        texts.append(context.name)
        if context.kind:
            texts.append(KIND_TEXT[context.kind])
        if context.team:
            texts.append(context.team)
    for relationship in diagram.relationships:
        texts.append(relationship_label(relationship))
    return texts


def context_map_to_yaml(diagram: ContextMapDiagram, include_layout: bool = True) -> str:
    from docforge.diagrams.extended5 import dump_extended

    data: Dict[str, object] = {"type": "context-map"}
    if diagram.title:
        data["title"] = diagram.title
    if diagram.style:
        data["style"] = diagram.style
    if include_layout and diagram.layout:
        data["layout"] = diagram.layout
    if diagram.legend:
        data["legend"] = diagram.legend
    if diagram.orientation != "auto":
        data["orientation"] = diagram.orientation
    contexts: List[Dict[str, object]] = []
    for context in diagram.contexts:
        entry: Dict[str, object] = {"id": context.id, "name": context.name}
        if context.kind:
            entry["kind"] = context.kind
        if context.team:
            entry["team"] = context.team
        if context.legacy:
            entry["legacy"] = True
        if include_layout and context.at is not None:
            entry["at"] = list(context.at)
        contexts.append(entry)
    data["contexts"] = contexts
    if diagram.relationships:
        relationships: List[Dict[str, object]] = []
        for relationship in diagram.relationships:
            entry = {"upstream": relationship.upstream, "downstream": relationship.downstream}
            if relationship.patterns:
                entry["patterns"] = list(relationship.patterns)
            if relationship.label:
                entry["label"] = relationship.label
            relationships.append(entry)
        data["relationships"] = relationships
    return dump_extended(data)


def _problem(rule: str, message: str):
    from docforge.diagrams.validate import DiagramProblem

    return DiagramProblem(rule, message)
