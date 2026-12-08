"""Mermaid export (platform N R6). Lossy by design.

GitHub, GitLab and many wikis draw Mermaid themselves, so a diagram exported
this way can be read and edited where it is published. Mermaid lays the figure
out again, so the export keeps the model (elements, frames, relations, labels
and technologies) and drops what DocForge drew: positions, icons, styles, line
kinds, pills, step badges and the key. :func:`mermaid_dropped` lists them.

- C4 context, container and component diagrams become ``C4Context``,
  ``C4Container`` and ``C4Component``.
- A deployment diagram becomes ``flowchart LR`` (or ``TB``) with one
  ``subgraph`` per node.
- A sequence diagram becomes ``sequenceDiagram``.
- A swimlane becomes a ``flowchart`` with one ``subgraph`` per lane.
- A class diagram becomes ``classDiagram``, an entity-relationship diagram
  ``erDiagram`` (without attributes: Mermaid needs a type for each, which the
  model does not hold) and a state machine ``stateDiagram-v2``.
- Any other diagram with elements and relations becomes a ``flowchart``.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from docforge.diagrams.model import DiagramError

HEADER = "%% Exported from a diagram model. Layout, icons and styles are not kept."

C4_TYPES = {
    "c4-context": "C4Context",
    "c4-container": "C4Container",
    "c4-component": "C4Component",
}
# DocForge element kind -> C4-Mermaid macro (internal, external).
C4_MACROS = {
    "person": ("Person", "Person_Ext"),
    "system": ("System", "System_Ext"),
    "container": ("Container", "Container_Ext"),
    "database": ("ContainerDb", "ContainerDb_Ext"),
    "queue": ("ContainerQueue", "ContainerQueue_Ext"),
    "component": ("Component", "Component_Ext"),
}
C4_BOUNDARIES = {
    "enterprise": "Enterprise_Boundary",
    "system": "System_Boundary",
    "container": "Container_Boundary",
}
SEQUENCE_ARROWS = {"sync": "->>", "async": "-)", "reply": "-->>"}


def _text(value) -> str:
    """A label safe inside Mermaid double quotes."""
    return str(value or "").replace('"', "#quot;").replace("\n", " ").strip()


def _ident(value: str) -> str:
    """Mermaid identifiers: letters, digits and underscores."""
    ident = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in str(value))
    # Mermaid reserves these words as node ids.
    return f"{ident}_" if ident.lower() in ("end", "graph", "subgraph", "style", "class") else ident


def _parents(frames) -> Dict[str, str]:
    """Which frame directly holds each element or frame."""
    parent: Dict[str, str] = {}
    for frame in frames:
        for member in frame.contains:
            parent.setdefault(member, frame.id)
    return parent


def _c4(diagram) -> List[str]:
    lines = [C4_TYPES[diagram.type]]
    if diagram.title:
        lines.append(f"title {_text(diagram.title)}")
    frames = list(getattr(diagram, "boundaries", None) or ())
    by_id = {frame.id: frame for frame in frames}
    parent = _parents(frames)
    elements = {element.id: element for element in diagram.elements}

    def element_line(element, indent: str) -> str:
        internal, external = C4_MACROS.get(element.kind, ("System", "System_Ext"))
        macro = external if getattr(element, "external", False) else internal
        if diagram.type == "c4-context" and element.kind in ("database", "queue"):
            macro = "SystemDb_Ext" if getattr(element, "external", False) else "SystemDb"
        args = [_ident(element.id), f'"{_text(element.label)}"']
        technology = getattr(element, "technology", None)
        description = getattr(element, "description", None)
        if macro.startswith(("Container", "Component")):
            args.append(f'"{_text(technology)}"')
        if description:
            args.append(f'"{_text(description)}"')
        return f"{indent}{macro}({', '.join(args)})"

    def frame_lines(frame, indent: str) -> List[str]:
        macro = C4_BOUNDARIES.get(getattr(frame, "kind", None) or "system", "System_Boundary")
        out = [f'{indent}{macro}({_ident(frame.id)}, "{_text(frame.label)}") {{']
        for member in frame.contains:
            if member in by_id:
                out += frame_lines(by_id[member], indent + "  ")
            elif member in elements:
                out.append(element_line(elements[member], indent + "  "))
        out.append(f"{indent}}}")
        return out

    for element in diagram.elements:
        if element.id not in parent:
            lines.append(element_line(element, ""))
    for frame in frames:
        if frame.id not in parent:
            lines += frame_lines(frame, "")
    for relation in diagram.relations:
        macro = "BiRel" if getattr(relation, "bidirectional", False) else "Rel"
        args = [_ident(relation.from_), _ident(relation.to), f'"{_text(relation.label)}"']
        if getattr(relation, "technology", None):
            args.append(f'"{_text(relation.technology)}"')
        lines.append(f"{macro}({', '.join(args)})")
    return lines


def _shape(element) -> str:
    label = _text(element.label)
    technology = getattr(element, "technology", None)
    if technology:
        label += f"<br/>{_text(technology)}"
    kind = getattr(element, "kind", "")
    ident = _ident(element.id)
    if kind == "database":
        return f'{ident}[("{label}")]'
    if kind == "queue":
        return f'{ident}[["{label}"]]'
    if kind == "person":
        return f'{ident}(["{label}"])'
    return f'{ident}["{label}"]'


def _flowchart(diagram, frames) -> List[str]:
    direction = "TB" if getattr(diagram, "direction", "LR") == "TB" else "LR"
    if getattr(diagram, "type", "") == "deployment":
        direction = "LR"
    lines = [f"flowchart {direction}"]
    if getattr(diagram, "title", None):
        lines.insert(0, f"---\ntitle: {_text(diagram.title)}\n---")
    by_id = {frame.id: frame for frame in frames}
    parent = _parents(frames)
    elements = {element.id: element for element in diagram.elements}

    def frame_lines(frame, indent: str) -> List[str]:
        out = [f'{indent}subgraph {_ident(frame.id)}["{_text(frame.label)}"]']
        for member in frame.contains:
            if member in by_id:
                out += frame_lines(by_id[member], indent + "  ")
            elif member in elements:
                out.append(indent + "  " + _shape(elements[member]))
        out.append(f"{indent}end")
        return out

    for element in diagram.elements:
        if element.id not in parent:
            lines.append("  " + _shape(element))
    for frame in frames:
        if frame.id not in parent:
            lines += frame_lines(frame, "  ")
    for relation in diagram.relations:
        label = _text(relation.label)
        technology = getattr(relation, "technology", None)
        if technology:
            label = f"{label} [{_text(technology)}]" if label else _text(technology)
        arrow = "<-->" if getattr(relation, "bidirectional", False) else "-->"
        source, target = _ident(relation.from_), _ident(relation.to)
        lines.append(f'  {source} {arrow}|"{label}"| {target}' if label else f"  {source} {arrow} {target}")
    return lines


def _sequence(diagram) -> List[str]:
    lines = ["sequenceDiagram"]
    if diagram.title:
        lines.append(f"  title {_text(diagram.title)}")
    for participant in diagram.participants:
        keyword = "actor" if participant.kind == "person" else "participant"
        lines.append(f'  {keyword} {_ident(participant.id)} as {_text(participant.label)}')
    for message in diagram.messages:
        arrow = SEQUENCE_ARROWS.get(message.kind, "->>")
        label = _text(message.label)
        if message.technology:
            label += f" [{_text(message.technology)}]"
        lines.append(f"  {_ident(message.from_)}{arrow}{_ident(message.to)}: {label}")
    return lines


def _swimlane(diagram) -> List[str]:
    direction = "TB" if getattr(diagram, "direction", "LR") == "TB" else "LR"
    lines = [f"flowchart {direction}"]
    if getattr(diagram, "title", None):
        lines.insert(0, f"---\ntitle: {_text(diagram.title)}\n---")
    for lane in diagram.lanes:
        lines.append(f'  subgraph {_ident(lane.id)}["{_text(lane.label)}"]')
        for step in diagram.steps:
            if step.lane != lane.id:
                continue
            ident, label = _ident(step.id), _text(getattr(step, "label", None) or "")
            if step.kind == "start":
                lines.append(f"    {ident}((start))")
            elif step.kind == "end":
                lines.append(f"    {ident}(((end)))")
            elif step.kind == "decision":
                lines.append(f'    {ident}{{"{label}"}}')
            else:
                lines.append(f'    {ident}["{label}"]')
        lines.append("  end")
    for flow in diagram.flows:
        label = _text(getattr(flow, "label", None) or "")
        source, target = _ident(flow.from_), _ident(flow.to)
        lines.append(f'  {source} -->|"{label}"| {target}' if label else f"  {source} --> {target}")
    return lines


CLASS_ARROWS = {
    "association": "--",
    "directed-association": "-->",
    "aggregation": "o--",
    "composition": "*--",
    "generalization": "--|>",
    "realization": "..|>",
    "dependency": "..>",
}
# Crow's foot ends as Mermaid writes them on the left and on the right.
ER_LEFT = {"one": "||", "zero-or-one": "|o", "one-or-many": "}|", "zero-or-many": "}o", "many": "}o"}
ER_RIGHT = {"one": "||", "zero-or-one": "o|", "one-or-many": "|{", "zero-or-many": "o{", "many": "o{"}


def _member(line: str) -> str:
    """A UML member without the space after its visibility: ``-id: OrderId``."""
    text = str(line).strip()
    if len(text) > 1 and text[0] in "+-#~" and text[1] == " ":
        text = text[0] + text[2:].lstrip()
    return text.replace("{", "(").replace("}", ")")


def _class_diagram(diagram) -> List[str]:
    lines = ["classDiagram"]
    for box in diagram.classes:
        name = _ident(box.id)
        lines.append(f'  class {name}["{_text(box.name)}"]')
        if box.stereotype:
            lines.append(f"  <<{_text(box.stereotype)}>> {name}")
        lines.extend(f"  {name} : {_member(item)}" for item in box.attributes + box.operations)
    for relation in diagram.relations:
        left = f' "{_text(relation.from_multiplicity)}"' if relation.from_multiplicity else ""
        right = f'"{_text(relation.to_multiplicity)}" ' if relation.to_multiplicity else ""
        label = f" : {_text(relation.label)}" if relation.label else ""
        lines.append(
            f"  {_ident(relation.from_)}{left} {CLASS_ARROWS[relation.kind]} {right}{_ident(relation.to)}{label}"
        )
    return lines


def _er_diagram(diagram) -> List[str]:
    lines = ["erDiagram"]
    for entity in diagram.entities:
        name = _ident(entity.id)
        lines.append(f'  {name}["{_text(entity.name)}"]' if entity.name != name else f"  {name}")
    for relation in diagram.relations:
        line = ".." if not relation.identifying else "--"
        arrow = ER_LEFT[relation.from_cardinality] + line + ER_RIGHT[relation.to_cardinality]
        lines.append(f'  {_ident(relation.from_)} {arrow} {_ident(relation.to)} : "{_text(relation.label)}"')
    return lines


def _state_diagram(diagram) -> List[str]:
    lines = ["stateDiagram-v2"]
    kinds = {state.id: state.kind for state in diagram.states}

    def end(identifier: str) -> str:
        return "[*]" if kinds.get(identifier) in ("initial", "final") else _ident(identifier)

    for state in diagram.states:
        if state.kind == "choice":
            lines.append(f"  state {_ident(state.id)} <<choice>>")
        elif state.kind == "state":
            lines.append(f'  state "{_text(state.label)}" as {_ident(state.id)}')
            lines.extend(f"  {_ident(state.id)} : {_text(item)}" for item in state.activities())
    for transition in diagram.transitions:
        text = transition.text()
        label = f" : {_text(text)}" if text else ""
        lines.append(f"  {end(transition.from_)} --> {end(transition.to)}{label}")
    return lines


def diagram_to_mermaid(diagram) -> str:
    """The diagram as Mermaid source, with a header saying what is not kept."""
    kind = getattr(diagram, "type", "")
    if kind in C4_TYPES:
        body = _c4(diagram)
    elif kind == "sequence":
        body = _sequence(diagram)
    elif kind == "swimlane":
        body = _swimlane(diagram)
    elif kind == "deployment":
        body = _flowchart(diagram, list(getattr(diagram, "nodes", None) or ()))
    elif kind == "class-diagram":
        body = _class_diagram(diagram)
    elif kind == "er-diagram":
        body = _er_diagram(diagram)
    elif kind == "state-machine":
        body = _state_diagram(diagram)
    elif hasattr(diagram, "elements") and hasattr(diagram, "relations"):
        frames = list(getattr(diagram, "boundaries", None) or getattr(diagram, "nodes", None) or ())
        body = _flowchart(diagram, frames)
    else:
        raise DiagramError(f"a {kind} diagram has no Mermaid export")
    if body and body[0].startswith("---"):
        return body[0] + "\n" + HEADER + "\n" + "\n".join(body[1:]) + "\n"
    return HEADER + "\n" + "\n".join(body) + "\n"


def mermaid_dropped(diagram) -> List[str]:
    """What a Mermaid export of this diagram leaves out."""
    dropped: List[str] = ["layout"]
    elements = list(getattr(diagram, "elements", None) or ())
    frames = list(getattr(diagram, "boundaries", None) or ()) + list(getattr(diagram, "nodes", None) or ())
    if any(getattr(item, "at", None) for item in elements):
        dropped.append("positions")
    if any(getattr(item, "icon", None) for item in elements + frames) or getattr(diagram, "icons", None):
        dropped.append("icons")
    if getattr(diagram, "style", None):
        dropped.append("style")
    if getattr(diagram, "lines", None):
        dropped.append("line kinds")
    if getattr(diagram, "relation_labels", None) == "technology":
        dropped.append("pills")
    relations = list(getattr(diagram, "relations", None) or ())
    if any(getattr(relation, "step", None) for relation in relations):
        dropped.append("step badges")
    if getattr(diagram, "legend", None) != "none":
        dropped.append("key")
    if getattr(diagram, "type", "") == "sequence" and getattr(diagram, "fragments", None):
        dropped.append("fragments")
    return dropped


def lossy_problem(diagram) -> Optional[object]:
    """The info ``diagram_export_lossy`` naming what the export dropped."""
    from docforge.diagrams.validate import DiagramProblem

    dropped = mermaid_dropped(diagram)
    return DiagramProblem(
        "diagram_export_lossy",
        "the Mermaid export keeps elements, frames, relations and labels; it drops "
        + ", ".join(dropped),
        "info",
    )
