"""Import Mermaid and D2 diagrams into the DocForge diagram YAML.

Only the subset described in ``docs/specs/diagrams-phase6-import-autolayout.md``
is understood. Anything else stops the import with the line number, so a
statement is never silently dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pydantic import ValidationError

from docforge.diagrams.deployment import DeploymentDiagram
from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    Boundary,
    Diagram,
    DiagramError,
    Relation,
)
from docforge.diagrams.sequence import Fragment, SequenceDiagram

DEFAULT_TYPE = "c4-container"
# Types a Mermaid C4 call or a D2 node can build: the other diagram types come
# from their own source form (a sequence header, a deployment header or a
# flowchart with subgraphs).
C4_IMPORT_TYPES = ("c4-context", "c4-container", "c4-component")
DEFAULT_RELATION_LABEL = "uses"
MERMAID_SUFFIXES = (".mmd", ".mermaid")
D2_SUFFIXES = (".d2",)

# Person/System/Container variants of the Mermaid C4 syntax, with their kind and
# whether they are outside the system in scope.
C4_ELEMENTS: Dict[str, Tuple[str, bool]] = {
    "Person": ("person", False),
    "Person_Ext": ("person", True),
    "System": ("system", False),
    "System_Ext": ("system", True),
    "SystemDb": ("database", False),
    "SystemQueue": ("queue", False),
    "Container": ("container", False),
    "Container_Ext": ("container", True),
    "ContainerDb": ("database", False),
    "ContainerQueue": ("queue", False),
    "Component": ("component", False),
    "Component_Ext": ("component", True),
    "ComponentDb": ("database", False),
    "ComponentQueue": ("queue", False),
}
C4_CONTEXT_TYPES = {
    "C4Context": "c4-context",
    "C4Container": "c4-container",
    "C4Component": "c4-component",
}
C4_TECHNOLOGY_SUFFIXES = ("Db", "Queue")
C4_BOUNDARIES = {
    "System_Boundary": "system",
    "Container_Boundary": "container",
    "Enterprise_Boundary": "enterprise",
    "Boundary": None,
}
C4_RELATIONS = frozenset({"Rel", "Rel_D", "Rel_U", "Rel_L", "Rel_R"})
C4_BIDIRECTIONAL = frozenset({"BiRel", "BiRel_D", "BiRel_U", "BiRel_L", "BiRel_R"})
C4_STYLING = frozenset({"UpdateLayoutConfig", "UpdateRelStyle", "UpdateElementStyle"})

D2_SHAPES = {"person": "person", "cylinder": "database", "queue": "queue", "rectangle": "container"}
D2_DIRECTIONS = {"right": "LR", "down": "TB"}

_BOUNDARY_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")
_C4_CALL = re.compile(r"^(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\((?P<args>.*)\)\s*(?P<brace>\{)?$")
_C4_TITLE = re.compile(r"^title\b\s*:?\s*(?P<title>.+)$")
_FLOW_HEADER = re.compile(r"^(?P<kind>flowchart|graph)\s+(?P<direction>[A-Za-z]{2})$")
_SUBGRAPH = re.compile(
    r"^subgraph\s+(?P<id>[A-Za-z_][A-Za-z0-9_-]*)\s*\[\s*(?P<label>.+?)\s*\]$"
)
_NODE = re.compile(
    r"^(?P<id>[A-Za-z_][A-Za-z0-9_-]*)"
    r"(?:"
    r"\[\("  # database: id[(Label)]
    r"(?P<database>[^)\]]*)\)\]"
    r"|\(\((?P<person>[^\n]*?)\)\)"
    r"|\(\[(?P<stadium>[^\]]*)\]\)"
    r"|\[(?P<rectangle>[^\]]*)\]"
    r"|\((?P<rounded>[^)]*)\)"
    r"|>(?P<flag>[^\]]*)\]"
    r")?"
)
_FLOW_ARROWS = (
    re.compile(r"\s*-->\s*\|(?P<label>[^|]*)\|\s*"),
    re.compile(r"\s*--\s+(?P<label>[^-]+?)\s+-->\s*"),
    re.compile(r"\s*-->\s*"),
    re.compile(r"\s*---\s*"),
)
# A swimlane node: a circle, a diamond, a rectangle or a rounded box.
_SWIMLANE_NODE = re.compile(
    r"^(?P<id>[A-Za-z_][A-Za-z0-9_-]*)"
    r"(?:"
    r"\(\((?P<circle>[^\n]*?)\)\)"
    r"|\{(?P<diamond>[^}]*)\}"
    r"|\[(?P<rectangle>[^\]]*)\]"
    r"|\((?P<rounded>[^)]*)\)"
    r")?$"
)
# ``a -->|label| b``, ``a -- text --> b``, ``a --> b`` and ``a --- b``, split
# before each node so the node id never eats an arrow's hyphens.
_SWIMLANE_FLOW_SPLIT = re.compile(
    r"\s*-->\s*\|(?P<label>[^|]*)\|\s*"
    r"|\s*--\s+(?P<text>[^-]+?)\s+-->\s*"
    r"|\s*-->\s*"
    r"|\s*---\s*"
)
_SWIMLANE_SUBGRAPH = re.compile(
    r"^subgraph\s+(?P<id>[A-Za-z_][A-Za-z0-9_-]*)\s*\[\s*(?P<label>.+?)\s*\]$"
)
_D2_DIRECTION = re.compile(r"^direction\s*:\s*(?P<value>\w+)\s*$")
_D2_SHAPE = re.compile(r"^(?P<id>[A-Za-z_][A-Za-z0-9_.-]*)\.shape\s*:\s*(?P<value>\w+)\s*$")
_D2_TOOLTIP = re.compile(r"^(?P<id>[A-Za-z_][A-Za-z0-9_.-]*)\.tooltip\s*:\s*(?P<value>.+)$")
_D2_ICON = re.compile(r"^(?P<id>[A-Za-z_][A-Za-z0-9_.-]*)\.icon\s*:\s*(?P<value>.+)$")
_D2_CONTAINER = re.compile(
    r"^(?P<id>[A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(?P<label>.*?)\s*\{\s*(?P<members>.*)$"
)
_D2_MEMBER = re.compile(r"^(?P<id>[A-Za-z_][A-Za-z0-9_.-]*)\s*(?::\s*(?P<label>.+))?$")
_D2_DECLARATION = re.compile(
    r"^(?P<id>[A-Za-z_][A-Za-z0-9_.-]*)\s*:\s*(?P<label>.+)$"
)
_D2_EDGE = re.compile(
    r"^(?P<left>[A-Za-z_][A-Za-z0-9_.-]*)\s*"
    r"(?P<arrow><->|->|<-|--)\s*"
    r"(?P<right>[A-Za-z_][A-Za-z0-9_.-]*)"
    r"(?:\s*:\s*(?P<label>.+))?$"
)
_SEQUENCE_PARTICIPANT = re.compile(
    r"^(?P<kind>participant|actor)\s+(?P<id>[A-Za-z_][A-Za-z0-9_-]*)"
    r"(?:\s+as\s+(?P<label>.+))?$"
)
_SEQUENCE_MESSAGE = re.compile(
    r"^(?P<from>[A-Za-z_][A-Za-z0-9_-]*?)\s*(?P<arrow>-->>|->>|-\))\s*"
    r"(?P<to>[A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(?P<label>.+)$"
)
_SEQUENCE_FRAGMENT = re.compile(
    r"^(?P<kind>loop|alt|opt|par|critical)\b\s*(?P<label>.*)$"
)
_SEQUENCE_ARROWS = {"->>": "sync", "-)": "async", "-->>": "reply"}


class DiagramImportError(DiagramError):
    """An import stopped at a line it cannot translate."""


@dataclass(frozen=True)
class ImportedDiagram:
    """The imported diagram and the statements that were ignored on the way."""

    diagram: Diagram
    notes: Tuple[str, ...] = ()
    # The YAML exactly as an image embedded it (R13); written back unchanged.
    source_text: Optional[str] = None
    # Recognition confidence (R15): "element:<id>" or "relation:<n>" -> percent.
    confidence: Optional[Dict[str, Optional[float]]] = None


@dataclass
class _Node:
    """A node while the source is being read, before it becomes an element."""

    id: str
    label: str
    kind: str = "container"
    technology: Optional[str] = None
    description: Optional[str] = None
    external: bool = False
    icon: Optional[str] = None
    declared: bool = False


@dataclass
class _Collector:
    """Ordered elements, boundaries and relations shared by both importers."""

    diagram_type: str
    title: Optional[str] = None
    direction: str = "TB"
    nodes: Dict[str, _Node] = field(default_factory=dict)
    node_lines: Dict[str, int] = field(default_factory=dict)
    boundaries: List[Tuple[str, str, List[str], Optional[str]]] = field(default_factory=list)
    relations: List[Tuple[str, str, str, Optional[str], bool]] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def node(self, element_id: str, line: int) -> _Node:
        node = self.nodes.get(element_id)
        if node is None:
            node = _Node(element_id, element_id)
            self.nodes[element_id] = node
            self.node_lines[element_id] = line
        return node

    def declare(
        self,
        element_id: str,
        label: str,
        line: int,
        kind: str = "container",
        technology: Optional[str] = None,
        description: Optional[str] = None,
        external: bool = False,
    ) -> _Node:
        existing = self.nodes.get(element_id)
        if existing is not None and existing.declared and existing.label != label:
            raise DiagramImportError(
                f"line {line}: '{element_id}' was already declared as "
                f"'{existing.label}' on line {self.node_lines[element_id]}"
            )
        node = self.node(element_id, line)
        if not node.declared:
            node.kind = kind
            node.label = label or node.label
            node.declared = True
        node.technology = technology or node.technology
        node.description = description or node.description
        node.external = external or node.external
        return node

    def relation(
        self,
        source: str,
        target: str,
        label: str,
        technology: Optional[str],
        bidirectional: bool = False,
    ) -> None:
        self.relations.append(
            (source, target, label or DEFAULT_RELATION_LABEL, technology, bidirectional)
        )

    def boundary(self, boundary_id: str, label: str, kind: Optional[str] = None) -> int:
        self.boundaries.append((boundary_id, label, [], kind))
        return len(self.boundaries) - 1

    def diagram(self) -> Diagram:
        try:
            return Diagram.model_validate(
                {
                    "type": self.diagram_type,
                    "title": self.title,
                    "layout": "auto",
                    "direction": self.direction,
                    "elements": [
                        {
                            "id": node.id,
                            "kind": node.kind,
                            "label": node.label,
                            "technology": node.technology,
                            "description": node.description,
                            "external": node.external,
                            "icon": node.icon,
                        }
                        for node in self.nodes.values()
                    ],
                    "boundaries": [
                        Boundary(
                            id=boundary_id,
                            label=label,
                            contains=list(contains),
                            kind=kind,
                        )
                        for boundary_id, label, contains, kind in self.boundaries
                    ],
                    "relations": [
                        Relation(
                            **{
                                "from": source,
                                "to": target,
                                "label": label,
                                "technology": technology,
                                "bidirectional": bidirectional,
                            }
                        )
                        for source, target, label, technology, bidirectional in self.relations
                    ],
                }
            )
        except ValidationError as error:
            raise DiagramImportError(f"the imported diagram is not valid: {error}") from error


# Entry points


IMAGE_SUFFIXES = (".svg", ".png", ".pdf", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff")
RASTER_STOP = (
    "'{name}' is a raster image with no diagram source in it, so it is not converted. "
    "Put it in a document as it is (![...]({name})), redraw it by hand or with an "
    "assistant and compare the two with 'docforge diagram compare <yaml> {name}', "
    "or read it as a draft with --recognise (needs the 'vision' extra)."
)


def _import_image(path: Path, suffix: str, diagram_type: Optional[str], recognise: bool = False) -> ImportedDiagram:
    """R13: exact from an embedded source, approximate from vector shapes."""
    from docforge.diagrams.embed import read_source

    embedded = read_source(path) if suffix in (".svg", ".png") else None
    if embedded is not None and embedded.kind == "docforge":
        from docforge.diagrams.model import parse_diagram

        try:
            diagram = parse_diagram(embedded.text)
        except Exception as error:  # the YAML is checked as any diagram file is
            raise DiagramImportError(f"the embedded diagram source is not valid: {error}") from error
        if diagram_type is not None and diagram.type != diagram_type:
            raise DiagramImportError(
                f"the embedded diagram is a {diagram.type} diagram, not {diagram_type}"
            )
        return ImportedDiagram(
            diagram, ("exact import: the DocForge source embedded in the image",), embedded.text
        )
    if embedded is not None and embedded.kind == "drawio":
        from docforge.diagrams.drawio_import import import_drawio

        imported = import_drawio(embedded.text, diagram_type=diagram_type)
        return ImportedDiagram(
            imported.diagram, ("exact import: the draw.io diagram embedded in the image",) + imported.notes
        )
    if suffix == ".svg":
        from docforge.diagrams.svg_import import import_svg

        return import_svg(path.read_text(encoding="utf-8"), diagram_type)
    if suffix == ".pdf":
        from docforge.diagrams.svg_import import import_pdf

        return import_pdf(path, diagram_type)
    if recognise:
        from docforge.diagrams.recognise import recognise as read_picture

        return read_picture(path, diagram_type)
    raise DiagramImportError(RASTER_STOP.format(name=path.name))


def import_file(path: Path, diagram_type: Optional[str] = None, recognise: bool = False) -> ImportedDiagram:
    """Import one Mermaid, D2, draw.io, PlantUML or image file, chosen by its suffix."""
    suffix = path.suffix.lower()
    if suffix in IMAGE_SUFFIXES:
        return _import_image(path, suffix, diagram_type, recognise)
    if suffix == ".drawio" or path.name.lower().endswith(".drawio.xml"):
        from docforge.diagrams.drawio_import import import_drawio

        return import_drawio(path.read_text(encoding="utf-8"), diagram_type=diagram_type)
    if suffix in (".puml", ".plantuml", ".pu", ".iuml"):
        from docforge.diagrams.plantuml import import_plantuml

        return import_plantuml(path.read_text(encoding="utf-8"), diagram_type=diagram_type)
    source = path.read_text(encoding="utf-8")
    if suffix in MERMAID_SUFFIXES:
        return import_mermaid(source, diagram_type=diagram_type)
    if suffix in D2_SUFFIXES:
        return import_d2(source, diagram_type=diagram_type)
    raise DiagramImportError(
        f"cannot import '{path.name}': use a .mmd, .mermaid, .d2, .drawio, .puml, .svg, .png or .pdf file"
    )


def _checked_type(diagram_type: Optional[str], default: str) -> str:
    if diagram_type is None:
        return default
    if diagram_type not in C4_IMPORT_TYPES:
        raise DiagramImportError(
            f"unknown diagram type '{diagram_type}'; use one of: "
            f"{', '.join(C4_IMPORT_TYPES)} (deployment, sequence and swimlane "
            "come from their own Mermaid headers)"
        )
    return diagram_type


def _checked_id(value: str, line: int) -> str:
    if not re.match(ELEMENT_ID_PATTERN, value):
        raise DiagramImportError(
            f"line {line}: '{value}' cannot be an element id; "
            "use lower-case letters, digits, '_' and '-'"
        )
    return value


# Mermaid


def import_mermaid(source: str, diagram_type: Optional[str] = None) -> ImportedDiagram:
    """Import a Mermaid C4 or flowchart diagram."""
    lines = source.splitlines()
    first = next(
        (
            (number, line.strip())
            for number, line in enumerate(lines, 1)
            if line.strip() and not line.strip().startswith("%%")
        ),
        None,
    )
    if first is None:
        raise DiagramImportError("line 1: the Mermaid source is empty")

    number, header = first
    if diagram_type == "swimlane":
        if not _FLOW_HEADER.match(header):
            raise DiagramImportError(
                f"line {number}: a swimlane import needs a Mermaid flowchart with "
                "subgraphs, not this diagram type"
            )
        return _import_swimlane(lines, number, header)
    if diagram_type == "dataflow":
        raise DiagramImportError(
            "a data flow diagram is written as YAML; the Mermaid importer does "
            "not build one"
        )
    if header == "sequenceDiagram":
        _validated_type(diagram_type, "sequence")
        return _import_sequence(lines, number)
    if header == "C4Deployment":
        return _import_c4_deployment(lines, number, header, diagram_type)
    if header in C4_CONTEXT_TYPES:
        return _import_c4(lines, number, header, diagram_type)
    if _FLOW_HEADER.match(header):
        return _import_flowchart(lines, number, header, diagram_type)
    raise DiagramImportError(
        f"line {number}: unsupported Mermaid diagram type '{header}'; "
        "supported: C4Context, C4Container, C4Component, C4Deployment, sequenceDiagram, "
        "flowchart, graph"
    )


def split_arguments(arguments: str) -> List[str]:
    """Split ``a, "b, c", d`` at top-level commas, then unquote each part."""
    parts: List[str] = []
    current: List[str] = []
    quoted = False
    for character in arguments:
        if character == '"':
            quoted = not quoted
            current.append(character)
        elif character == "," and not quoted:
            parts.append("".join(current))
            current = []
        else:
            current.append(character)
    if current or arguments.strip():
        parts.append("".join(current))
    cleaned = []
    for part in parts:
        value = part.strip()
        if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
            value = value[1:-1]
        cleaned.append(value)
    return cleaned


def _import_c4(
    lines: List[str], header_line: int, header: str, diagram_type: Optional[str]
) -> ImportedDiagram:
    if header not in C4_CONTEXT_TYPES:
        raise DiagramImportError(
            f"line {header_line}: unsupported Mermaid C4 diagram type '{header}'; "
            "supported: C4Context, C4Container, C4Component"
        )
    default_type = C4_CONTEXT_TYPES[header]
    collector = _Collector(diagram_type=_checked_type(diagram_type, default_type))
    stack: List[int] = []

    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("%%") or number == header_line:
            continue

        title = _C4_TITLE.match(line)
        if title:
            collector.title = title.group("title").strip()
            continue

        if line == "}":
            if not stack:
                raise DiagramImportError(f"line {number}: '}}' without an open boundary")
            stack.pop()
            continue

        call = _C4_CALL.match(line)
        if call is None:
            raise DiagramImportError(f"line {number}: unsupported statement '{line}'")

        name = call.group("name")
        arguments = split_arguments(call.group("args"))
        opens_boundary = bool(call.group("brace"))

        if name in C4_STYLING:
            collector.notes.append(f"line {number}: ignored {name} (styling only)")
            continue

        if name in C4_BOUNDARIES:
            if len(arguments) < 2:
                raise DiagramImportError(f"line {number}: {name} needs an id and a label")
            if not opens_boundary:
                raise DiagramImportError(f"line {number}: {name} must open a '{{' block")
            boundary_id = _checked_id(arguments[0], number)
            collector.boundary(boundary_id, arguments[1], C4_BOUNDARIES[name])
            if stack:
                # A boundary written inside another one nests in it.
                collector.boundaries[stack[-1]][2].append(boundary_id)
            stack.append(len(collector.boundaries) - 1)
            continue

        if opens_boundary:
            raise DiagramImportError(f"line {number}: unexpected '{{' after {name}")

        if name in C4_ELEMENTS:
            kind, external = C4_ELEMENTS[name]
            if len(arguments) < 2:
                raise DiagramImportError(f"line {number}: {name} needs an id and a label")
            element_id = _checked_id(arguments[0], number)
            label = arguments[1]
            if not label:
                raise DiagramImportError(f"line {number}: {name} needs a non-empty label")
            technology = None
            description = None
            carries_technology = (
                name.startswith("Container")
                or name.startswith("Component")
                or name.endswith(C4_TECHNOLOGY_SUFFIXES)
            )
            if carries_technology:
                technology = arguments[2] if len(arguments) > 2 else None
                description = arguments[3] if len(arguments) > 3 else None
            else:
                description = arguments[2] if len(arguments) > 2 else None
            collector.declare(
                element_id,
                label,
                number,
                kind=kind,
                technology=technology or None,
                description=description or None,
                external=external,
            )
            if stack:
                collector.boundaries[stack[-1]][2].append(element_id)
            continue

        if name in C4_RELATIONS or name in C4_BIDIRECTIONAL:
            if len(arguments) < 3:
                raise DiagramImportError(
                    f"line {number}: {name} needs a source, a target and a label"
                )
            source_id = _checked_id(arguments[0], number)
            target_id = _checked_id(arguments[1], number)
            for element_id in (source_id, target_id):
                if element_id not in collector.nodes:
                    raise DiagramImportError(
                        f"line {number}: {name} names '{element_id}', which is not declared"
                    )
            label = arguments[2]
            technology = arguments[3] if len(arguments) > 3 else None
            # A BiRel is one symmetric relationship, drawn with two arrowheads,
            # not two relations that would be offset and drawn as two arrows.
            collector.relation(
                source_id,
                target_id,
                label,
                technology or None,
                bidirectional=name in C4_BIDIRECTIONAL,
            )
            continue

        raise DiagramImportError(f"line {number}: unsupported statement '{line}'")

    if stack:
        raise DiagramImportError(
            f"line {len(lines)}: boundary '{collector.boundaries[stack[-1]][0]}' is never closed"
        )
    _require_members(collector)
    return ImportedDiagram(collector.diagram(), tuple(collector.notes))


def _require_members(collector: _Collector) -> None:
    for boundary_id, _, contains, _ in collector.boundaries:
        if not contains:
            raise DiagramImportError(
                f"boundary '{boundary_id}' has no elements; remove it or add elements inside"
            )


# Mermaid C4 deployment


def _validated_type(diagram_type: Optional[str], expected: str) -> str:
    if diagram_type is None:
        return expected
    if diagram_type != expected:
        raise DiagramImportError(
            f"this source imports as '{expected}', not '{diagram_type}'"
        )
    return expected


def _c4_element_arguments(
    name: str, arguments: List[str], line: int
) -> Tuple[str, str, str, Optional[str], Optional[str], bool]:
    """id, kind, label, technology, description, external for one C4 call."""
    kind, external = C4_ELEMENTS[name]
    if len(arguments) < 2:
        raise DiagramImportError(f"line {line}: {name} needs an id and a label")
    element_id = _checked_id(arguments[0], line)
    label = arguments[1]
    if not label:
        raise DiagramImportError(f"line {line}: {name} needs a non-empty label")
    carries_technology = (
        name.startswith("Container")
        or name.startswith("Component")
        or name.endswith(C4_TECHNOLOGY_SUFFIXES)
    )
    technology: Optional[str] = None
    description: Optional[str] = None
    if carries_technology:
        technology = arguments[2] if len(arguments) > 2 else None
        description = arguments[3] if len(arguments) > 3 else None
    else:
        description = arguments[2] if len(arguments) > 2 else None
    return element_id, kind, label, technology or None, description or None, external


def _import_c4_deployment(
    lines: List[str], header_line: int, header: str, diagram_type: Optional[str]
) -> ImportedDiagram:
    """Import ``C4Deployment`` with nested ``Deployment_Node`` blocks."""
    _validated_type(diagram_type, "deployment")
    title: Optional[str] = None
    nodes: List[Dict[str, object]] = []
    node_index: Dict[str, int] = {}
    elements: Dict[str, Dict[str, object]] = {}
    relations: List[Tuple[str, str, str, Optional[str], bool]] = []
    stack: List[str] = []
    notes: List[str] = []

    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("%%") or number == header_line:
            continue

        found_title = _C4_TITLE.match(line)
        if found_title:
            title = found_title.group("title").strip()
            continue

        if line == "}":
            if not stack:
                raise DiagramImportError(f"line {number}: '}}' without an open deployment node")
            node = nodes[node_index[stack.pop()]]
            if not node["contains"]:
                raise DiagramImportError(
                    f"line {number}: deployment node '{node['id']}' has no members"
                )
            continue

        call = _C4_CALL.match(line)
        if call is None:
            raise DiagramImportError(f"line {number}: unsupported statement '{line}'")
        name = call.group("name")
        arguments = split_arguments(call.group("args"))
        opens_block = bool(call.group("brace"))

        if name in C4_STYLING:
            notes.append(f"line {number}: ignored {name} (styling only)")
            continue

        if name == "Deployment_Node":
            if len(arguments) < 2:
                raise DiagramImportError(
                    f"line {number}: Deployment_Node needs an id and a label"
                )
            if not opens_block:
                raise DiagramImportError(
                    f"line {number}: Deployment_Node must open a '{{' block"
                )
            node_id = _checked_id(arguments[0], number)
            if node_id in node_index:
                raise DiagramImportError(f"line {number}: '{node_id}' is declared twice")
            node: Dict[str, object] = {
                "id": node_id,
                "label": arguments[1],
                "technology": arguments[2] if len(arguments) > 2 and arguments[2] else None,
                "contains": [],
            }
            node_index[node_id] = len(nodes)
            nodes.append(node)
            if stack:
                parent = nodes[node_index[stack[-1]]]
                parent["contains"].append(node_id)
            stack.append(node_id)
            continue

        if opens_block:
            raise DiagramImportError(f"line {number}: unexpected '{{' after {name}")

        if name in C4_ELEMENTS:
            element_id, kind, label, technology, description, external = _c4_element_arguments(
                name, arguments, number
            )
            if element_id in elements:
                raise DiagramImportError(f"line {number}: '{element_id}' is declared twice")
            # A deployment element must be one of its own kinds; a Mermaid
            # Component is drawn as a container in a deployment diagram.
            if kind == "component":
                kind = "container"
            elements[element_id] = {
                "id": element_id,
                "kind": kind,
                "label": label,
                "technology": technology,
                "description": description,
                "external": external,
            }
            if stack:
                nodes[node_index[stack[-1]]]["contains"].append(element_id)
            continue

        if name in C4_RELATIONS or name in C4_BIDIRECTIONAL:
            if len(arguments) < 3:
                raise DiagramImportError(
                    f"line {number}: {name} needs a source, a target and a label"
                )
            source_id = _checked_id(arguments[0], number)
            target_id = _checked_id(arguments[1], number)
            for element_id in (source_id, target_id):
                if element_id not in elements:
                    raise DiagramImportError(
                        f"line {number}: {name} names '{element_id}', which is not declared"
                    )
            label = arguments[2]
            technology = arguments[3] if len(arguments) > 3 else None
            relations.append(
                (
                    source_id,
                    target_id,
                    label,
                    technology or None,
                    name in C4_BIDIRECTIONAL,
                )
            )
            continue

        raise DiagramImportError(f"line {number}: unsupported statement '{line}'")

    if stack:
        raise DiagramImportError(
            f"line {len(lines)}: deployment node '{stack[-1]}' is never closed"
        )
    if not elements:
        raise DiagramImportError("the imported deployment diagram has no elements")
    try:
        diagram = DeploymentDiagram.model_validate(
            {
                "type": "deployment",
                "title": title,
                "layout": "auto",
                "elements": list(elements.values()),
                "nodes": nodes,
                "relations": [
                    {
                        "from": source,
                        "to": target,
                        "label": label,
                        "technology": technology,
                        "bidirectional": bidirectional,
                    }
                    for source, target, label, technology, bidirectional in relations
                ],
            }
        )
    except ValidationError as error:
        raise DiagramImportError(f"the imported deployment diagram is not valid: {error}") from error
    return ImportedDiagram(diagram, tuple(notes))


# Mermaid sequence


def _import_sequence(lines: List[str], header_line: int) -> ImportedDiagram:
    """Import a Mermaid ``sequenceDiagram`` into the sequence type."""
    title: Optional[str] = None
    order: List[str] = []
    participants: Dict[str, Dict[str, object]] = {}
    messages: List[Tuple[str, str, str, Optional[str], str]] = []
    fragments: List[Fragment] = []
    stack: List[Dict[str, object]] = []

    def ensure(participant_id: str) -> Dict[str, object]:
        if participant_id not in participants:
            participants[participant_id] = {
                "id": participant_id,
                "kind": "container",
                "label": participant_id,
            }
            order.append(participant_id)
        return participants[participant_id]

    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("%%") or number == header_line:
            continue

        if line == "end":
            if not stack:
                raise DiagramImportError(f"line {number}: 'end' without an open fragment")
            opening = stack.pop()
            if len(messages) <= int(opening["first"]) - 1:
                raise DiagramImportError(
                    f"line {number}: fragment '{opening['kind']}' has no messages"
                )
            fragments.append(
                Fragment(
                    kind=str(opening["kind"]),
                    label=str(opening["label"]),
                    first=int(opening["first"]),
                    last=len(messages),
                )
            )
            continue

        declared = _SEQUENCE_PARTICIPANT.match(line)
        if declared:
            participant_id = _checked_id(declared.group("id"), number)
            participant = ensure(participant_id)
            participant["kind"] = "person" if declared.group("kind") == "actor" else "container"
            participant["label"] = (
                (declared.group("label") or "").strip().strip('"') or participant_id
            )
            continue

        fragment = _SEQUENCE_FRAGMENT.match(line)
        if fragment:
            label = fragment.group("label").strip() or fragment.group("kind")
            stack.append(
                {
                    "kind": fragment.group("kind"),
                    "label": label,
                    "first": len(messages) + 1,
                }
            )
            continue

        message = _SEQUENCE_MESSAGE.match(line)
        if message:
            source_id = _checked_id(message.group("from"), number)
            target_id = _checked_id(message.group("to"), number)
            label = message.group("label").strip()
            if not label:
                raise DiagramImportError(f"line {number}: a message needs a label")
            ensure(source_id)
            ensure(target_id)
            messages.append(
                (source_id, target_id, label, None, _SEQUENCE_ARROWS[message.group("arrow")])
            )
            continue

        if line.startswith("title"):
            title = line[len("title") :].strip()
            continue

        raise DiagramImportError(f"line {number}: unsupported statement '{line}'")

    if stack:
        kind = stack[-1]["kind"]
        raise DiagramImportError(
            f"line {len(lines)}: fragment '{kind}' is never closed"
        )
    if not messages:
        raise DiagramImportError("the imported sequence diagram has no messages")
    try:
        diagram = SequenceDiagram.model_validate(
            {
                "type": "sequence",
                "title": title,
                "participants": [participants[key] for key in order],
                "messages": [
                    {
                        "from": source,
                        "to": target,
                        "label": label,
                        "technology": technology,
                        "kind": kind,
                    }
                    for source, target, label, technology, kind in messages
                ],
                "fragments": [fragment.model_dump() for fragment in fragments],
            }
        )
    except ValidationError as error:
        raise DiagramImportError(f"the imported sequence diagram is not valid: {error}") from error
    return ImportedDiagram(diagram)


def _import_flowchart(
    lines: List[str], header_line: int, header: str, diagram_type: Optional[str]
) -> ImportedDiagram:
    direction = _FLOW_HEADER.match(header).group("direction").upper()
    if direction not in ("TD", "TB", "LR"):
        raise DiagramImportError(
            f"line {header_line}: direction '{direction}' is not supported; use TB or LR"
        )
    collector = _Collector(
        diagram_type=_checked_type(diagram_type, DEFAULT_TYPE),
        direction="LR" if direction == "LR" else "TB",
    )
    boundary_stack: List[int] = []

    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("%%") or number == header_line:
            continue

        if line == "end":
            if not boundary_stack:
                raise DiagramImportError(f"line {number}: 'end' without an open subgraph")
            boundary_stack.pop()
            continue

        subgraph = _SUBGRAPH.match(line)
        if subgraph:
            if boundary_stack:
                raise DiagramImportError(f"line {number}: nested subgraphs are not supported")
            boundary_id = _checked_id(subgraph.group("id"), number)
            collector.boundary(boundary_id, subgraph.group("label").strip().strip('"'))
            boundary_stack.append(len(collector.boundaries) - 1)
            continue
        if line.startswith("subgraph"):
            raise DiagramImportError(
                f"line {number}: unsupported subgraph; use 'subgraph id [Label]'"
            )

        _parse_flow_statement(collector, line, number, boundary_stack)

    if boundary_stack:
        raise DiagramImportError(
            f"line {len(lines)}: subgraph "
            f"'{collector.boundaries[boundary_stack[-1]][0]}' is never closed"
        )
    _require_members(collector)
    return ImportedDiagram(collector.diagram(), tuple(collector.notes))


def _parse_flow_statement(
    collector: _Collector, line: str, number: int, boundary_stack: List[int]
) -> None:
    start = _flow_node_at(collector, line, 0, number)
    if start is None:
        raise DiagramImportError(f"line {number}: unsupported statement '{line}'")
    source, position = start
    _register_flow_node(collector, source, number, boundary_stack)

    while position < len(line):
        label = ""
        matched = 0
        for pattern in _FLOW_ARROWS:
            arrow = pattern.match(line[position:])
            if arrow:
                label = arrow.groupdict().get("label") or ""
                matched = arrow.end()
                break
        if not matched:
            raise DiagramImportError(
                f"line {number}: unsupported syntax '{line[position:].strip()}'"
            )
        position += matched

        target = _flow_node_at(collector, line, position, number)
        if target is None:
            raise DiagramImportError(f"line {number}: a relation ends without a target node")
        element_id, position = target
        _register_flow_node(collector, element_id, number, boundary_stack)
        collector.relation(source, element_id, label.strip(), None)
        source = element_id


def _flow_node_at(
    collector: _Collector, line: str, position: int, number: int
) -> Optional[Tuple[str, int]]:
    remainder = line[position:]
    stripped = remainder.lstrip()
    offset = position + (len(remainder) - len(stripped))
    match = _NODE.match(stripped)
    if match is None:
        return None
    element_id = _checked_id(match.group("id"), number)
    shapes = (
        ("database", "database"),
        ("person", "person"),
        ("stadium", "container"),
        ("rectangle", "container"),
        ("rounded", "container"),
        ("flag", "container"),
    )
    for group, kind in shapes:
        label = match.group(group)
        if label is None:
            continue
        collector.declare(element_id, label or element_id, number, kind=kind)
        break
    else:
        collector.node(element_id, number)
    return element_id, offset + match.end()


def _register_flow_node(
    collector: _Collector, element_id: str, number: int, boundary_stack: List[int]
) -> None:
    collector.node(element_id, number)
    if boundary_stack:
        contains = collector.boundaries[boundary_stack[-1]][2]
        if element_id not in contains:
            contains.append(element_id)


# Mermaid swimlanes


@dataclass
class _SwimlaneNode:
    """A step while the flowchart is being read."""

    id: str
    lane: str
    kind: str
    label: str
    line: int


def _import_swimlane(
    lines: List[str], header_line: int, header: str
) -> ImportedDiagram:
    """Import a Mermaid flowchart whose subgraphs become swimlane bands."""
    from docforge.diagrams.swimlane import (
        SwimlaneDiagram,
        SwimlaneFlow,
        SwimlaneLane,
        SwimlaneStep,
    )

    direction = _FLOW_HEADER.match(header).group("direction").upper()
    if direction not in ("TD", "TB", "LR"):
        raise DiagramImportError(
            f"line {header_line}: direction '{direction}' is not supported; use TB or LR"
        )
    lanes: List[Tuple[str, str]] = []
    nodes: Dict[str, _SwimlaneNode] = {}
    order: List[str] = []
    flows: List[Tuple[str, str, str]] = []
    current: Optional[str] = None

    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("%%") or number == header_line:
            continue

        if line == "end":
            if current is None:
                raise DiagramImportError(f"line {number}: 'end' without an open subgraph")
            current = None
            continue

        subgraph = _SWIMLANE_SUBGRAPH.match(line)
        if subgraph:
            if current is not None:
                raise DiagramImportError(f"line {number}: nested subgraphs are not supported")
            lane_id = _checked_id(subgraph.group("id"), number)
            if any(lane_id == lane for lane, _ in lanes):
                raise DiagramImportError(f"line {number}: duplicate lane '{lane_id}'")
            lanes.append((lane_id, subgraph.group("label").strip().strip('"')))
            current = lane_id
            continue
        if line.startswith("subgraph"):
            raise DiagramImportError(
                f"line {number}: unsupported subgraph; use 'subgraph id [Label]'"
            )

        if "-->" in line or "---" in line:
            _parse_swimlane_flow(line, number, nodes, flows)
            continue

        declaration = _swimlane_declaration(line, number)
        if declaration is None:
            raise DiagramImportError(f"line {number}: unsupported statement '{line}'")
        if current is None:
            raise DiagramImportError(
                f"line {number}: step '{declaration[0]}' is outside a subgraph; "
                "every step belongs to a lane"
            )
        element_id, kind, label = declaration
        existing = nodes.get(element_id)
        if existing is not None:
            if existing.label != label or existing.kind != kind:
                raise DiagramImportError(
                    f"line {number}: '{element_id}' was already declared on line {existing.line}"
                )
            continue
        nodes[element_id] = _SwimlaneNode(element_id, current, kind, label, number)
        order.append(element_id)

    if current is not None:
        raise DiagramImportError(
            f"line {len(lines)}: subgraph '{current}' is never closed"
        )
    if not lanes:
        raise DiagramImportError(
            "the flowchart has no subgraph; a swimlane needs at least one lane"
        )
    for lane_id, _ in lanes:
        if not any(node.lane == lane_id for node in nodes.values()):
            raise DiagramImportError(
                f"lane '{lane_id}' has no steps; remove it or add steps inside"
            )

    targets = {target for _, target, _ in flows}
    sources = {source for source, _, _ in flows}
    steps = []
    for element_id in order:
        node = nodes[element_id]
        kind = node.kind
        if kind == "circle":
            if element_id not in targets:
                kind = "start"
            elif element_id not in sources:
                kind = "end"
            else:
                kind = "event"
        steps.append(
            SwimlaneStep(
                id=node.id,
                lane=node.lane,
                kind=kind,
                label=node.label if kind in ("task", "decision", "event") else None,
            )
        )

    diagram = SwimlaneDiagram(
        title=None,
        direction="LR" if direction == "LR" else "TB",
        lanes=[SwimlaneLane(id=lane, label=label) for lane, label in lanes],
        steps=steps,
        flows=[
            SwimlaneFlow(**{"from": source, "to": target, "label": label or None})
            for source, target, label in flows
        ],
    )
    return ImportedDiagram(diagram)


def _swimlane_declaration(line: str, number: int) -> Optional[Tuple[str, str, str]]:
    """One node declared on its own line: id, kind and label."""
    match = _SWIMLANE_NODE.match(line)
    if match is None or match.end() != len(line):
        return None
    element_id = _checked_id(match.group("id"), number)
    label = match.group("circle") or match.group("diamond")
    label = label or match.group("rectangle") or match.group("rounded")
    if match.group("circle") is not None:
        return element_id, "circle", (label or element_id).strip()
    if match.group("diamond") is not None:
        return element_id, "decision", (label or element_id).strip()
    return element_id, "task", (label or element_id).strip()


def _parse_swimlane_flow(
    line: str,
    number: int,
    nodes: Dict[str, _SwimlaneNode],
    flows: List[Tuple[str, str, str]],
) -> None:
    """Read ``a -->|label| b``, with both steps declared in a lane first."""
    separators = list(_SWIMLANE_FLOW_SPLIT.finditer(line))
    if not separators:
        raise DiagramImportError(f"line {number}: unsupported syntax '{line}'")
    pieces: List[str] = []
    labels: List[str] = []
    position = 0
    for separator in separators:
        pieces.append(line[position : separator.start()])
        groups = separator.groupdict()
        labels.append((groups.get("label") or groups.get("text") or "").strip())
        position = separator.end()
    pieces.append(line[position:])

    ids: List[str] = []
    for piece in pieces:
        declaration = _swimlane_declaration(piece.strip(), number)
        if declaration is None:
            raise DiagramImportError(
                f"line {number}: a flow names a step with unsupported syntax '{piece.strip()}'"
            )
        element_id = declaration[0]
        if element_id not in nodes:
            raise DiagramImportError(
                f"line {number}: flow names '{element_id}', which is not declared inside a subgraph"
            )
        ids.append(element_id)

    for index, label in enumerate(labels):
        flows.append((ids[index], ids[index + 1], label))


# D2


def _strip_d2_comment(line: str) -> str:
    """Drop a ``#`` comment, but never inside a quoted label."""
    quoted = False
    for index, character in enumerate(line):
        if character == '"':
            quoted = not quoted
        elif character == "#" and not quoted:
            return line[:index].rstrip()
    return line


def import_d2(source: str, diagram_type: Optional[str] = None) -> ImportedDiagram:
    """Import the supported subset of a D2 diagram."""
    if diagram_type == "swimlane":
        raise DiagramImportError(
            "a swimlane is imported from a Mermaid flowchart with subgraphs; "
            "D2 containers become C4 boundaries"
        )
    if diagram_type == "dataflow":
        raise DiagramImportError(
            "a data flow diagram is written as YAML; the D2 importer does not "
            "build one"
        )
    collector = _Collector(diagram_type=_checked_type(diagram_type, DEFAULT_TYPE))
    lines = source.splitlines()
    container_id: Optional[str] = None

    for number, raw in enumerate(lines, 1):
        line = _strip_d2_comment(raw).strip()
        if not line:
            continue

        if container_id is not None:
            if line.startswith("}"):
                remaining = line[1:].strip()
                container_id = None
                if remaining:
                    raise DiagramImportError(f"line {number}: unsupported syntax '{remaining}'")
                continue
            for member in line.split(";"):
                member = member.strip()
                if not member:
                    continue
                match = _D2_MEMBER.match(member)
                if match is None:
                    raise DiagramImportError(f"line {number}: unsupported syntax '{member}'")
                _d2_register(
                    collector,
                    match.group("id"),
                    (match.group("label") or "").strip(),
                    number,
                    inside=container_id,
                )
            continue

        direction = _D2_DIRECTION.match(line)
        if direction:
            value = direction.group("value")
            if value not in D2_DIRECTIONS:
                raise DiagramImportError(
                    f"line {number}: direction '{value}' is not supported; use right or down"
                )
            collector.direction = D2_DIRECTIONS[value]
            continue

        shape = _D2_SHAPE.match(line)
        if shape:
            value = shape.group("value")
            if value not in D2_SHAPES:
                raise DiagramImportError(
                    f"line {number}: shape '{value}' is not supported; "
                    "use person, cylinder, queue or rectangle"
                )
            element_id = _d2_id(shape.group("id"), number)
            collector.node(element_id, number).kind = D2_SHAPES[value]
            continue

        tooltip = _D2_TOOLTIP.match(line)
        if tooltip:
            element_id = _d2_id(tooltip.group("id"), number)
            collector.node(element_id, number)
            collector.notes.append(
                f"line {number}: ignored tooltip on '{element_id}' (styling only)"
            )
            continue

        icon_line = _D2_ICON.match(line)
        if icon_line:
            element_id = _d2_id(icon_line.group("id"), number)
            collector.node(element_id, number)
            url = icon_line.group("value").strip().strip('"').strip("'")
            from docforge.diagrams.icons.theme import icon_url_id

            icon_id = icon_url_id(url)
            if icon_id is None:
                collector.notes.append(
                    f"line {number}: could not map icon URL '{url}' on "
                    f"'{element_id}' to a pack id; ignored"
                )
            else:
                collector.nodes[element_id].icon = icon_id
            continue

        opened = _D2_CONTAINER.match(line)
        if opened:
            boundary_id = _checked_id(opened.group("id"), number)
            label = opened.group("label").strip().strip('"') or boundary_id
            collector.boundary(boundary_id, label)
            members = opened.group("members").strip()
            container_id = boundary_id
            if members:
                for member in members.split(";"):
                    member = member.strip().rstrip("}").strip()
                    if not member:
                        continue
                    match = _D2_MEMBER.match(member)
                    if match is None:
                        raise DiagramImportError(f"line {number}: unsupported syntax '{member}'")
                    _d2_register(
                        collector,
                        match.group("id"),
                        (match.group("label") or "").strip(),
                        number,
                        inside=boundary_id,
                    )
                if opened.group("members").rstrip().endswith("}"):
                    container_id = None
            continue

        edge = _D2_EDGE.match(line)
        if edge:
            arrow = edge.group("arrow")
            left = _d2_register(collector, edge.group("left"), "", number)
            right = _d2_register(collector, edge.group("right"), "", number)
            label = (edge.group("label") or "").strip().strip('"')
            if arrow == "<-":
                collector.relation(right, left, label, None)
            else:
                # D2's <-> is one symmetric edge, like Mermaid's BiRel.
                collector.relation(
                    left, right, label, None, bidirectional=arrow == "<->"
                )
            continue

        declaration = _D2_DECLARATION.match(line)
        if declaration:
            _d2_register(
                collector,
                declaration.group("id"),
                declaration.group("label").strip(),
                number,
            )
            continue

        raise DiagramImportError(f"line {number}: unsupported statement '{line}'")

    if container_id is not None:
        raise DiagramImportError(f"line {len(lines)}: container '{container_id}' is never closed")
    _require_members(collector)
    return ImportedDiagram(collector.diagram(), tuple(collector.notes))


def _d2_key(value: str) -> str:
    """The element a D2 reference points at: ``platform.api`` is element ``api``."""
    return value.rsplit(".", 1)[-1]


def _d2_id(value: str, line: int) -> str:
    return _checked_id(_d2_key(value), line)


def _d2_register(
    collector: _Collector,
    reference: str,
    label: str,
    line: int,
    inside: Optional[str] = None,
) -> str:
    """Record a declared or mentioned D2 node; returns the element id."""
    element_id = _d2_id(reference, line)
    node = collector.node(element_id, line)
    if label:
        node.label = label.strip().strip('"')
    parent = inside or (reference.rsplit(".", 1)[0] if "." in reference else None)
    if parent:
        if not _BOUNDARY_ID.match(parent):
            raise DiagramImportError(f"line {line}: '{parent}' cannot be a boundary id")
        for boundary_id, _, contains, _ in collector.boundaries:
            if boundary_id == parent and element_id not in contains:
                contains.append(element_id)
    return element_id
