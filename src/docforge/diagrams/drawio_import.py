"""Import one draw.io page as diagram YAML (platform N R9).

A page exported by DocForge carries each cell's model fields as ``docforge_*``
attributes of an ``<object>`` (draw.io keeps them under "Edit Data"), so the
import gives back the same elements, frames, relations and ``at`` cells.

Any other draw.io file is read from what it draws:

- containers (``container=1``, or a vertex other vertices sit in) become
  frames: deployment nodes, or C4 boundaries;
- vertices become elements. A ``[Kind: technology]`` line in the text names
  the C4 kind and technology; otherwise the shape decides (a cylinder is a
  database, an actor a person, a process shape a queue). A known vendor shape
  becomes ``icon:`` through the reverse of the R5 mapping; any other shape
  becomes a container, with an info naming it;
- edges between two elements become relations with their labels;
- vertex centres snap to a grid, which gives the ``at`` cells.
"""

from __future__ import annotations

import base64
import html
import re
import zlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote
from xml.etree import ElementTree

from pydantic import ValidationError

from docforge.diagrams.importers import DiagramImportError, ImportedDiagram
from docforge.diagrams.model import ELEMENT_ID_PATTERN, Diagram

DATA_PREFIX = "docforge_"
C4_KINDS = {
    "person": "person",
    "software system": "system",
    "system": "system",
    "container": "container",
    "component": "component",
    "database": "database",
    "queue": "queue",
}
IMPORT_TYPES = ("c4-context", "c4-container", "c4-component", "deployment")


class DrawioImportError(DiagramImportError):
    pass


@dataclass
class _Cell:
    id: str
    parent: str
    style: Dict[str, str]
    raw_style: str
    value: str
    data: Dict[str, str]
    vertex: bool
    edge: bool
    source: Optional[str]
    target: Optional[str]
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    children: List[str] = field(default_factory=list)


def _page_root(text: str) -> ElementTree.Element:
    """The ``<root>`` of the first page, inflating a compressed page."""
    try:
        document = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        raise DrawioImportError(f"not a draw.io file: {error}") from error
    if document.tag == "mxGraphModel":
        model = document
    else:
        page = document.find("diagram") if document.tag == "mxfile" else None
        if page is None:
            raise DrawioImportError("the draw.io file has no page")
        model = page.find("mxGraphModel")
        if model is None:
            packed = (page.text or "").strip()
            if not packed:
                raise DrawioImportError("the first draw.io page is empty")
            try:
                inflated = zlib.decompress(base64.b64decode(packed), -15).decode("utf-8")
                model = ElementTree.fromstring(unquote(inflated))
            except (ValueError, zlib.error, ElementTree.ParseError) as error:
                raise DrawioImportError(f"cannot read the compressed draw.io page: {error}") from error
    root = model.find("root")
    if root is None:
        raise DrawioImportError("the draw.io page has no cells")
    return root


def _style(raw: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    for index, part in enumerate((raw or "").split(";")):
        if not part:
            continue
        key, sep, value = part.partition("=")
        # A bare first word ("ellipse", "text", "image") names the shape.
        fields[key.strip()] = value.strip() if sep else ("1" if index else "__shape__")
    return fields


def _text_lines(value: str) -> List[str]:
    """The lines of an HTML label, as plain text."""
    value = re.sub(r"<\s*(br|/div|/p|hr)\s*/?>", "\n", value or "", flags=re.IGNORECASE)
    value = re.sub(r"<[^>]+>", "", value)
    return [line.strip() for line in html.unescape(value).split("\n") if line.strip()]


def _cells(root: ElementTree.Element) -> Dict[str, _Cell]:
    cells: Dict[str, _Cell] = {}
    for item in root:
        if item.tag == "mxCell":
            cell, wrapper = item, None
        elif item.tag in ("object", "UserObject"):
            cell, wrapper = item.find("mxCell"), item
            if cell is None:
                continue
        else:
            continue
        identifier = (wrapper if wrapper is not None else cell).attrib.get("id")
        if identifier is None:
            continue
        data = {}
        value = cell.attrib.get("value", "")
        if wrapper is not None:
            value = wrapper.attrib.get("label", value)
            data = {
                key[len(DATA_PREFIX):]: text
                for key, text in wrapper.attrib.items()
                if key.startswith(DATA_PREFIX)
            }
        geometry = cell.find("mxGeometry")
        raw_style = cell.attrib.get("style", "")
        entry = _Cell(
            id=identifier,
            parent=cell.attrib.get("parent", ""),
            style=_style(raw_style),
            raw_style=raw_style,
            value=value,
            data=data,
            vertex=cell.attrib.get("vertex") == "1",
            edge=cell.attrib.get("edge") == "1",
            source=cell.attrib.get("source"),
            target=cell.attrib.get("target"),
        )
        if geometry is not None and entry.vertex:
            entry.x = float(geometry.attrib.get("x", 0) or 0)
            entry.y = float(geometry.attrib.get("y", 0) or 0)
            entry.w = float(geometry.attrib.get("width", 0) or 0)
            entry.h = float(geometry.attrib.get("height", 0) or 0)
        cells[identifier] = entry
    for cell in cells.values():
        if cell.parent in cells:
            cells[cell.parent].children.append(cell.id)
    return cells


def _absolute(cells: Dict[str, _Cell], cell: _Cell) -> Tuple[float, float]:
    """Geometry in draw.io is relative to the parent container."""
    x, y = cell.x, cell.y
    parent = cells.get(cell.parent)
    while parent is not None and parent.vertex:
        x += parent.x
        y += parent.y
        parent = cells.get(parent.parent)
    return x, y


def snap(values: List[float], tolerance: float) -> Dict[float, int]:
    """Group nearby values into ordered grid lines."""
    index: Dict[float, int] = {}
    line, last = -1, None
    for value in sorted(set(values)):
        if last is None or value - last > tolerance:
            line += 1
        index[value] = line
        last = value
    return index


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-") or "element"
    return slug if slug[0].isalpha() else f"e-{slug}"


def _is_label_only(cell: _Cell) -> bool:
    return (
        cell.style.get("text") == "__shape__"
        or cell.style.get("edgeLabel") == "__shape__"
        or "edgeLabel" in cell.style
    )


def _heuristic_element(cell: _Cell, notes: List[str]) -> Dict[str, object]:
    from docforge.diagrams.icons.catalog import icon_for_drawio_shape

    lines = _text_lines(cell.value)
    label = lines[0] if lines else ""
    kind, technology, description = None, None, None
    rest = lines[1:]
    if rest and rest[0].startswith("[") and rest[0].endswith("]"):
        inner = rest[0][1:-1]
        name, _, tech = inner.partition(":")
        kind = C4_KINDS.get(name.strip().lower())
        technology = tech.strip() or None
        rest = rest[1:]
    if rest:
        description = " ".join(rest)
    shape = cell.style.get("shape", "")
    first = next((key for key, value in cell.style.items() if value == "__shape__"), "")
    icon_entry = icon_for_drawio_shape(cell.raw_style)
    icon = icon_entry.id if icon_entry is not None else None
    if kind is None:
        if shape.startswith("cylinder") or first == "cylinder" or "datastore" in shape:
            kind = "database"
        elif shape in ("umlActor", "actor") or first == "actor":
            kind = "person"
        elif shape in ("process", "queue") or first == "process":
            kind = "queue"
        elif icon is not None:
            kind = "container"
        else:
            kind = "container"
            drawn = shape or first
            if drawn and drawn not in ("rounded", "rect", "rectangle", "label"):
                notes.append(
                    f"cell '{cell.id}': shape '{drawn}' has no DocForge kind; imported as a container"
                )
    if not label:
        label = icon_entry.title if icon_entry is not None else cell.id
    external = cell.style.get("dashed") == "1" and kind in ("system", "person", "container")
    entry: Dict[str, object] = {"kind": kind, "label": label}
    if technology:
        entry["technology"] = technology
    if description:
        entry["description"] = description
    if external:
        entry["external"] = True
    if icon:
        entry["icon"] = icon
    return entry


def _data_element(data: Dict[str, str]) -> Dict[str, object]:
    entry: Dict[str, object] = {"kind": data["kind"], "label": data.get("label", "")}
    for key in ("technology", "description", "icon", "size"):
        if data.get(key):
            entry[key] = data[key]
    if data.get("external") == "1":
        entry["external"] = True
    if data.get("at"):
        entry["at"] = [int(part) for part in data["at"].split(",")]
    return entry


def import_drawio(source: str, diagram_type: Optional[str] = None):
    """Turn the first page of a draw.io file into a diagram (an ``ImportedDiagram``)."""
    from docforge.diagrams.deployment import DeploymentDiagram

    if diagram_type is not None and diagram_type not in IMPORT_TYPES:
        raise DrawioImportError(
            f"unknown diagram type '{diagram_type}'; use one of: {', '.join(IMPORT_TYPES)}"
        )
    cells = _cells(_page_root(source))
    notes: List[str] = []
    layer = cells.get("1")
    layer_data = layer.data if layer is not None else {}
    if layer_data.get("type") == "sequence":
        raise DrawioImportError("a sequence diagram is not imported from draw.io; import it from Mermaid or PlantUML")

    vertices = [cell for cell in cells.values() if cell.vertex and not _is_label_only(cell)]
    vertex_ids = {cell.id for cell in vertices}
    frames = [
        cell
        for cell in vertices
        if cell.data.get("frame") == "1"
        or (not cell.data.get("kind") and (
            cell.style.get("container") == "1"
            or any(child in vertex_ids for child in cell.children)
        ))
    ]
    frame_ids = {cell.id for cell in frames}
    members = [cell for cell in vertices if cell.id not in frame_ids]
    if not members:
        raise DrawioImportError("the draw.io page has no shapes to import")

    # Ids: the cell id when it is a valid DocForge id, else one from the label.
    ids: Dict[str, str] = {}
    taken = set()
    for cell in frames + members:
        candidate = cell.id if re.fullmatch(ELEMENT_ID_PATTERN, cell.id) else ""
        if not candidate or candidate in taken:
            lines = _text_lines(cell.value)
            base = _slug(cell.data.get("label") or (lines[0] if lines else "") or "element")
            candidate, number = base, 2
            while candidate in taken:
                candidate = f"{base}-{number}"
                number += 1
        taken.add(candidate)
        ids[cell.id] = candidate

    elements: List[Dict[str, object]] = []
    for cell in members:
        entry = _data_element(cell.data) if cell.data.get("kind") else _heuristic_element(cell, notes)
        entry = {"id": ids[cell.id], **entry}
        elements.append(entry)

    # at cells: kept from the data, else snapped from the centres.
    if not all("at" in entry for entry in elements):
        centres = {}
        for cell in members:
            x, y = _absolute(cells, cell)
            centres[cell.id] = (x + cell.w / 2, y + cell.h / 2)
        # Half the typical shape size: shapes stacked in one column share it
        # even when one is narrower (an actor, an icon) than the others.
        widths = sorted(cell.w for cell in members if cell.w) or [100.0]
        heights = sorted(cell.h for cell in members if cell.h) or [60.0]
        columns = snap([c[0] for c in centres.values()], widths[len(widths) // 2] / 2)
        rows = snap([c[1] for c in centres.values()], heights[len(heights) // 2] / 2)
        for cell, entry in zip(members, elements):
            x, y = centres[cell.id]
            entry["at"] = [rows[y], columns[x]]

    def frame_entry(cell: _Cell) -> Dict[str, object]:
        lines = _text_lines(cell.value)
        label = cell.data.get("label") or (lines[0] if lines else ids[cell.id])
        if not cell.data and " · " in label:
            label, _, technology = label.partition(" · ")
        else:
            technology = cell.data.get("technology") or (lines[1] if len(lines) > 1 else None)
        contains = [ids[child] for child in cell.children if child in ids]
        entry: Dict[str, object] = {"id": ids[cell.id], "label": label.strip(), "contains": contains}
        if technology:
            entry["technology"] = technology.strip()
        if cell.data.get("kind"):
            entry["kind"] = cell.data["kind"]
        if cell.data.get("icon"):
            entry["icon"] = cell.data["icon"]
        return entry

    frame_entries = [frame_entry(cell) for cell in frames]
    frame_entries = [entry for entry in frame_entries if entry["contains"]]

    relations: List[Dict[str, object]] = []
    member_ids = {cell.id for cell in members}
    for cell in cells.values():
        if not cell.edge:
            continue
        if cell.source not in member_ids or cell.target not in member_ids:
            notes.append(f"edge '{cell.id}' does not join two shapes; left out")
            continue
        if cell.data.get("label"):
            label, technology = cell.data["label"], cell.data.get("technology")
        else:
            lines = _text_lines(cell.value)
            technology = None
            if lines and lines[-1].startswith("[") and lines[-1].endswith("]"):
                technology = lines.pop()[1:-1].strip() or None
            label = " ".join(lines) or "Uses"
        relation: Dict[str, object] = {"from": ids[cell.source], "to": ids[cell.target], "label": label}
        if technology:
            relation["technology"] = technology
        both = cell.data.get("bidirectional") == "1" or (
            cell.style.get("startArrow") not in (None, "none") and not cell.data
        )
        if both:
            relation["bidirectional"] = True
        relations.append(relation)

    chosen = diagram_type or layer_data.get("type")
    if chosen is None:
        chosen = "deployment" if frame_entries else "c4-container"
    title = layer_data.get("title") or None
    payload: Dict[str, object] = {"type": chosen, "elements": elements, "relations": relations}
    if title:
        payload["title"] = title
    try:
        if chosen == "deployment":
            for entry in elements:
                if entry["kind"] == "component":
                    entry["kind"] = "container"
            payload["nodes"] = frame_entries
            diagram = DeploymentDiagram.model_validate(payload)
        else:
            if frame_entries:
                payload["boundaries"] = [
                    {key: value for key, value in entry.items() if key != "technology"}
                    for entry in frame_entries
                ]
            diagram = Diagram.model_validate(payload)
    except ValidationError as error:
        raise DrawioImportError(f"the imported diagram is not valid: {error}") from error
    return ImportedDiagram(diagram, tuple(notes))
