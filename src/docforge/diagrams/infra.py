"""One infrastructure model, several views (diagrams phase 17).

An ``infra-model`` describes an estate once: zones (clouds, sites, networks,
subnets, clusters) and the elements and relations inside them. A
``deployment`` block with ``model:`` and ``view:`` is expanded here into an
ordinary deployment diagram, so every layout, check and emitter treats a view
exactly like a hand-written block:

- ``level: 1 | 2 | 3`` keeps the zones and elements at or above that level;
  a shown zone whose children are all hidden becomes one box, and the lines of
  hidden elements are merged onto the box or frame that shows them.
- ``focus`` keeps one element and its neighbours, with their zones.
- ``state`` and ``moves_to`` give the today, target and transition views of
  one migration from one model.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Literal, Optional, Set, Tuple

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    ICON_FIELD_PATTERN,
    DiagramError,
    LineKind,
)

ZONE_KINDS = ("cloud", "site", "region", "network", "subnet", "cluster", "zone")
ELEMENT_KINDS = (
    "gateway",
    "firewall",
    "load-balancer",
    "endpoint",
    "workload",
    "store",
    "queue",
    "person",
    "system",
)
ZONE_LEVELS = {
    "cloud": 1,
    "site": 1,
    "region": 2,
    "network": 2,
    "subnet": 2,
    "cluster": 3,
    "zone": 3,
}
ELEMENT_LEVELS = {
    "gateway": 2,
    "firewall": 2,
    "load-balancer": 2,
    "endpoint": 3,
    "workload": 3,
    "store": 3,
    "queue": 3,
}
# How an infrastructure kind is drawn by the deployment renderer.
RENDER_KINDS = {
    "gateway": "container",
    "firewall": "container",
    "load-balancer": "container",
    "endpoint": "container",
    "workload": "container",
    "store": "database",
    "queue": "queue",
    "person": "person",
    "system": "system",
}
PLURALS = {
    "gateway": "gateways",
    "firewall": "firewalls",
    "load-balancer": "load balancers",
    "endpoint": "endpoints",
    "workload": "workloads",
    "store": "stores",
    "queue": "queues",
    "person": "people",
    "system": "systems",
}
MIGRATION_KIND = "migration"
# A transition view writes this before a retired item's label; the key reads it.
RETIRED_PREFIX = "Retired · "
State = Literal["kept", "moved", "new", "retired"]


class InfraZone(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: str = Field(..., min_length=1)
    kind: Literal["cloud", "site", "region", "network", "subnet", "cluster", "zone"]
    technology: Optional[str] = None
    # Given to the box the zone becomes when nothing is shown inside it.
    description: Optional[str] = None
    icon: Optional[str] = Field(None, pattern=ICON_FIELD_PATTERN)
    contains: List[str] = Field(default_factory=list)
    level: Optional[Literal[1, 2, 3]] = None
    state: State = "kept"
    moves_to: Optional[str] = Field(None, pattern=ELEMENT_ID_PATTERN)


class InfraElement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    kind: Literal[
        "gateway",
        "firewall",
        "load-balancer",
        "endpoint",
        "workload",
        "store",
        "queue",
        "person",
        "system",
    ]
    label: str = Field(..., min_length=1)
    technology: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = Field(None, pattern=ICON_FIELD_PATTERN)
    size: Literal["small", "normal", "wide"] = "small"
    level: Optional[Literal[1, 2, 3]] = None
    state: State = "kept"
    moves_to: Optional[str] = Field(None, pattern=ELEMENT_ID_PATTERN)


class InfraRelation(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: str = Field(..., alias="from", pattern=ELEMENT_ID_PATTERN)
    to: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: str = Field(..., min_length=1)
    technology: Optional[str] = None
    step: Optional[int] = Field(None, ge=1)
    line: Optional[str] = Field(None, pattern=ELEMENT_ID_PATTERN)


class InfraModel(BaseModel):
    """An ``infra-model`` block: draws nothing, feeds the views."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["infra-model"]
    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    title: Optional[str] = None
    lines: Dict[str, LineKind] = Field(default_factory=dict)
    zones: List[InfraZone] = Field(default_factory=list)
    elements: List[InfraElement] = Field(..., min_length=1)
    relations: List[InfraRelation] = Field(default_factory=list)


class InfraView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: Literal[1, 2, 3] = 3
    include: List[str] = Field(default_factory=list)
    exclude: List[str] = Field(default_factory=list)
    focus: Optional[str] = None
    depth: Literal[1, 2] = 1
    at: Dict[str, List[int]] = Field(default_factory=dict)
    transition: bool = False
    as_of: Literal["today", "target"] = "target"


# Registry: inline model blocks seen in the current document, and folders to
# resolve a model file against.

_MODELS: Dict[str, str] = {}
_MODEL_DIRS: List[Path] = []


def register_model_source(source: str) -> None:
    """Remember an inline ``infra-model`` block by its id (the last one wins)."""
    try:
        data = yaml.safe_load(source)
    except yaml.YAMLError:
        return
    if isinstance(data, dict) and data.get("type") == "infra-model" and data.get("id"):
        _MODELS[str(data["id"])] = source


def register_model_dir(directory: Path) -> None:
    directory = Path(directory).resolve()
    if directory in _MODEL_DIRS:
        _MODEL_DIRS.remove(directory)
    _MODEL_DIRS.insert(0, directory)


def _model_source(reference: str) -> str:
    path_part, _, wanted = reference.partition("#")
    if path_part.endswith((".yaml", ".yml")):
        candidates = [Path(path_part)] + [base / path_part for base in _MODEL_DIRS]
        for candidate in candidates:
            if candidate.is_file():
                text = candidate.read_text(encoding="utf-8")
                if not wanted:
                    return text
                try:
                    data = yaml.safe_load(text)
                except yaml.YAMLError as error:
                    raise DiagramError(f"model file '{path_part}' is not valid YAML: {error}")
                if isinstance(data, dict) and data.get("id") == wanted:
                    return text
                raise DiagramError(f"model file '{path_part}' holds no model '{wanted}'")
        raise DiagramError(f"model file '{path_part}' was not found")
    if reference in _MODELS:
        return _MODELS[reference]
    raise DiagramError(
        f"unknown model '{reference}'; add an infra-model block with that id to the "
        "document, or name a model file such as models/estate.yaml"
    )


def parse_model(data: dict) -> InfraModel:
    try:
        model = InfraModel.model_validate(data)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in item['loc'])}: {item['msg']}" for item in error.errors()
        )
        raise DiagramError(f"infra-model: {problems}") from error
    _validate_model(model)
    return model


def load_model(reference: str) -> InfraModel:
    data = yaml.safe_load(_model_source(reference))
    if not isinstance(data, dict) or data.get("type") != "infra-model":
        raise DiagramError(f"model '{reference}' is not an infra-model block")
    return parse_model(data)


def _validate_model(model: InfraModel) -> None:
    zone_ids = {zone.id for zone in model.zones}
    element_ids = {element.id for element in model.elements}
    duplicates = zone_ids & element_ids
    if duplicates or len(zone_ids) != len(model.zones) or len(element_ids) != len(model.elements):
        raise DiagramError("infra-model: every zone and element needs its own id")
    parents: Dict[str, str] = {}
    for zone in model.zones:
        for child in zone.contains:
            if child not in zone_ids and child not in element_ids:
                raise DiagramError(f"infra-model: zone '{zone.id}' contains unknown '{child}'")
            if child in parents:
                raise DiagramError(
                    f"infra-model: '{child}' is in both '{parents[child]}' and '{zone.id}'"
                )
            parents[child] = zone.id
    for zone in model.zones:
        seen = {zone.id}
        current = parents.get(zone.id)
        while current is not None:
            if current in seen:
                raise DiagramError(f"infra-model: zone '{zone.id}' contains itself through a cycle")
            seen.add(current)
            current = parents.get(current)
    known = zone_ids | element_ids
    for relation in model.relations:
        for end in (relation.from_, relation.to):
            if end not in element_ids:
                raise DiagramError(
                    f"infra-model: relation {relation.from_} -> {relation.to} names "
                    f"unknown element '{end}'"
                )
    states = {item.id: item.state for item in [*model.zones, *model.elements]}
    for item in [*model.zones, *model.elements]:
        if item.moves_to is None:
            continue
        if item.moves_to not in known:
            raise DiagramError(f"infra-model: '{item.id}' moves to unknown '{item.moves_to}'")
        if states[item.moves_to] not in ("new", "kept"):
            raise DiagramError(
                f"infra-model: '{item.id}' moves to '{item.moves_to}', which is "
                f"{states[item.moves_to]}; a move target must be new or kept"
            )


def model_problems(model: InfraModel) -> List[Tuple[str, str, str]]:
    """Warnings on a valid model: (rule, message, severity)."""
    problems: List[Tuple[str, str, str]] = []
    states = {item.id: item.state for item in [*model.zones, *model.elements]}
    parents = _parents(model)

    def state_of(element_id: str) -> str:
        current: Optional[str] = element_id
        while current is not None:
            if states.get(current) in ("retired", "new"):
                return states[current]
            current = parents.get(current)
        return states.get(element_id, "kept")

    for relation in model.relations:
        ends = (state_of(relation.from_), state_of(relation.to))
        if "retired" in ends and "new" in ends:
            problems.append(
                (
                    "infra_retired_in_use",
                    f"relation {relation.from_} -> {relation.to} links a retired item to a "
                    "new one; the retired side is still in use after the move",
                    "warning",
                )
            )
    for item in [*model.zones, *model.elements]:
        if item.state == "moved" and item.moves_to is None:
            problems.append(
                (
                    "infra_move_target_missing",
                    f"'{item.id}' is moved but names no moves_to; the transition view "
                    "cannot draw where it goes",
                    "warning",
                )
            )
    return problems


def _parents(model: InfraModel) -> Dict[str, str]:
    parents: Dict[str, str] = {}
    for zone in model.zones:
        for child in zone.contains:
            parents[child] = zone.id
    return parents


def zone_level(zone: InfraZone) -> int:
    return zone.level or ZONE_LEVELS[zone.kind]


def element_level(element: InfraElement, parent: Optional[str]) -> int:
    if element.level:
        return element.level
    if element.kind == "person":
        return 1 if parent is None else 2
    if element.kind == "system":
        return 1 if parent is None else 3
    return ELEMENT_LEVELS[element.kind]


# Expansion


def expand_view(data: dict) -> Tuple[dict, List[Tuple[str, str, str]]]:
    """Turn a view block into deployment data, with the notes it raised."""
    reference = data.get("model")
    if not isinstance(reference, str) or not reference.strip():
        raise DiagramError("model: name an infra-model id or a model file")
    try:
        view = InfraView.model_validate(data.get("view") or {})
    except ValidationError as error:
        problems = "; ".join(
            f"view.{'.'.join(str(p) for p in item['loc'])}: {item['msg']}"
            for item in error.errors()
        )
        raise DiagramError(problems) from error
    for forbidden in ("elements", "nodes", "relations"):
        if forbidden in data:
            raise DiagramError(
                f"a view takes its {forbidden} from the model; remove '{forbidden}' "
                "or drop 'model'"
            )
    model = load_model(reference.strip())
    return _expand(model, view, data)


# A merged line names at most this many technologies, then "+N".
MERGED_TECHNOLOGIES = 2


def _expand(model: InfraModel, view: InfraView, data: dict):
    notes: List[Tuple[str, str, str]] = []
    zones = {zone.id: zone for zone in model.zones}
    elements = {element.id: element for element in model.elements}
    parents = _parents(model)
    known = set(zones) | set(elements)
    for name in [*view.include, *view.exclude, *view.at, *( [view.focus] if view.focus else [])]:
        if name not in known:
            raise DiagramError(f"view names unknown id '{name}'")

    def ancestors(item: str) -> List[str]:
        found = []
        current = parents.get(item)
        while current is not None:
            found.append(current)
            current = parents.get(current)
        return found

    def descendants(zone_id: str) -> Set[str]:
        found: Set[str] = set()
        for child in zones[zone_id].contains:
            found.add(child)
            if child in zones:
                found |= descendants(child)
        return found

    # States: which items exist in this view, and where moved items go.
    def present(item_id: str) -> bool:
        item = zones.get(item_id) or elements[item_id]
        states = [item.state] + [zones[a].state for a in ancestors(item_id)]
        if view.transition:
            return True
        if view.as_of == "today":
            return "new" not in states
        return "retired" not in states and "moved" not in states

    # In the target view a moved or replaced item hands its lines to the item
    # it moves to; an element inside a moved zone follows its zone.
    redirect: Dict[str, str] = {}
    if not view.transition and view.as_of == "target":
        for item in [*model.zones, *model.elements]:
            if item.state in ("moved", "retired") and item.moves_to:
                redirect[item.id] = item.moves_to

    def redirected(item_id: str) -> Optional[str]:
        if item_id in redirect:
            return redirect[item_id]
        for ancestor in ancestors(item_id):
            if ancestor in redirect:
                return redirect[ancestor]
        return None

    # Visible items.
    if view.focus:
        if view.focus not in elements:
            raise DiagramError("view.focus must name an element")
        graph: Dict[str, Set[str]] = {}
        for relation in model.relations:
            graph.setdefault(relation.from_, set()).add(relation.to)
            graph.setdefault(relation.to, set()).add(relation.from_)
        keep = {view.focus}
        frontier = {view.focus}
        for _ in range(view.depth):
            frontier = {n for f in frontier for n in graph.get(f, ())} - keep
            keep |= frontier
        visible_elements = {e for e in keep if present(e)}
        visible_zones = {z for e in visible_elements for z in ancestors(e) if present(z)}
        scope = set(visible_elements) | set(visible_zones)
    else:
        scope: Set[str] = set(known)
        if view.include:
            scope = set()
            for item in view.include:
                scope.add(item)
                scope |= set(ancestors(item))
                if item in zones:
                    scope |= descendants(item)
        for item in view.exclude:
            scope.discard(item)
            if item in zones:
                scope -= descendants(item)
        visible_zones = {
            z for z in scope if z in zones and zone_level(zones[z]) <= view.level and present(z)
        }
        visible_elements = {
            e
            for e in scope
            if e in elements
            and element_level(elements[e], parents.get(e)) <= view.level
            and present(e)
            and all(a in visible_zones for a in ancestors(e) if a in scope)
        }
        # A zone outside the level hides its contents from the view too.
        visible_elements = {
            e for e in visible_elements if all(a in visible_zones for a in ancestors(e))
        }

    def has_visible_child(zone_id: str) -> bool:
        return any(
            child in visible_elements or (child in visible_zones and child in zones)
            for child in zones[zone_id].contains
        )

    # A shown zone with nothing shown inside is drawn as one box.
    zone_boxes = {
        z for z in visible_zones if not has_visible_child(z)
    }
    frames = visible_zones - zone_boxes

    # Where an element that is not drawn sends its lines.
    summary_boxes: Dict[str, List[str]] = {}

    def representative(element_id: str) -> Optional[str]:
        moved = redirected(element_id)
        if moved is not None:
            if moved in zones:
                return zone_representative(moved)
            element_id = moved
        if element_id not in scope:
            return None  # left out of the view by include, exclude or focus
        if element_id in visible_elements:
            return element_id
        if element_id in zone_boxes:
            return element_id
        if element_id in elements and not present(element_id):
            return None
        for ancestor in ancestors(element_id):
            if ancestor in zone_boxes:
                return ancestor
            if ancestor in frames:
                if view.focus:
                    return None
                box = f"{ancestor}--more"
                summary_boxes.setdefault(ancestor, [])
                if element_id not in summary_boxes[ancestor]:
                    summary_boxes[ancestor].append(element_id)
                return box
            if ancestor in visible_zones:
                return ancestor
        return None

    def zone_representative(zone_id: str) -> Optional[str]:
        """Where lines to a zone land: its box, or the box of a shown ancestor."""
        for candidate in [zone_id, *ancestors(zone_id)]:
            if candidate in zone_boxes:
                return candidate
            if candidate in frames:
                # A shown frame: the line lands on its first shown element,
                # or on the box that sums up its hidden ones.
                shown = [
                    element.id
                    for element in model.elements
                    if element.id in visible_elements and candidate in ancestors(element.id)
                ]
                if shown:
                    return shown[0]
                box = f"{candidate}--more"
                summary_boxes.setdefault(candidate, [])
                return box
        return None

    relations_by_pair: Dict[Tuple[str, str], List[InfraRelation]] = {}
    order: List[Tuple[str, str]] = []
    for relation in model.relations:
        if not view.transition and not (
            present(relation.from_) or redirected(relation.from_) is not None
        ):
            continue
        if not view.transition and not (
            present(relation.to) or redirected(relation.to) is not None
        ):
            continue
        source, target = representative(relation.from_), representative(relation.to)
        if source is None or target is None or source == target:
            continue
        pair = (source, target)
        if pair not in relations_by_pair:
            order.append(pair)
        relations_by_pair.setdefault(pair, []).append(relation)

    # Deployment data.
    out_elements: List[dict] = []
    status_label = {"new": "New", "retired": "Retired", "moved": "Moving"}

    def labelled(item) -> str:
        if view.transition and item.state in status_label:
            return f"{status_label[item.state]} · {item.label}"
        return item.label

    for element in model.elements:
        if element.id not in visible_elements:
            continue
        entry = {
            "id": element.id,
            "kind": RENDER_KINDS[element.kind],
            "label": labelled(element),
            "size": element.size,
        }
        if element.technology:
            entry["technology"] = element.technology
        if element.description:
            entry["description"] = element.description
        if element.icon:
            entry["icon"] = element.icon
        if element.kind == "system" and parents.get(element.id) is None:
            entry["external"] = True
        if view.transition and element.state == "retired":
            entry["external"] = True  # drawn with the dashed outline
        out_elements.append(entry)
    for zone in model.zones:
        if zone.id not in zone_boxes:
            continue
        entry = {"id": zone.id, "kind": "system", "label": labelled(zone), "size": "small"}
        if zone.technology:
            entry["technology"] = zone.technology
        if zone.description:
            entry["description"] = zone.description
        if zone.icon:
            entry["icon"] = zone.icon
        out_elements.append(entry)
    for zone_id, hidden in summary_boxes.items():
        if not hidden:
            hidden = [
                child
                for child in descendants(zone_id)
                if child in elements and child not in visible_elements
            ]
        counts: Dict[str, int] = {}
        for element_id in hidden:
            kind = elements[element_id].kind
            counts[kind] = counts.get(kind, 0) + 1
        label = ", ".join(
            f"{count} {PLURALS[kind] if count > 1 else kind.replace('-', ' ')}"
            for kind, count in counts.items()
        )
        out_elements.append(
            {"id": f"{zone_id}--more", "kind": "container", "label": label, "size": "small"}
        )
    if not out_elements:
        raise DiagramError("the view shows no element; lower the level or widen include")

    nodes: List[dict] = []
    for zone in model.zones:
        if zone.id not in frames:
            continue
        contains = [
            child
            for child in zone.contains
            if child in visible_elements or child in visible_zones
        ]
        if zone.id in summary_boxes:
            contains.append(f"{zone.id}--more")
        entry = {"id": zone.id, "label": labelled(zone), "contains": contains}
        if zone.technology:
            entry["technology"] = zone.technology
        if zone.icon:
            entry["icon"] = zone.icon
        nodes.append(entry)

    out_relations: List[dict] = []
    merged_steps = False
    done: Set[Tuple[str, str]] = set()
    for pair in order:
        if pair in done:
            continue
        # One line per direction: a two-way pair stays two single-headed lines,
        # each from the side that starts the call (Azure Well-Architected:
        # avoid bidirectional arrows).
        group = list(relations_by_pair[pair])
        done.add(pair)
        first = group[0]
        technologies: List[str] = []
        for relation in group:
            if relation.technology and relation.technology not in technologies:
                technologies.append(relation.technology)
        entry = {"from": pair[0], "to": pair[1], "label": first.label}
        if len(group) > 1:
            entry["label"] = f"{first.label} (+{len(group) - 1})"
        if technologies:
            # Two technologies name the pair; more would not fit on one line.
            shown = ", ".join(technologies[:MERGED_TECHNOLOGIES])
            if len(technologies) > MERGED_TECHNOLOGIES:
                shown += f" +{len(technologies) - MERGED_TECHNOLOGIES}"
            entry["technology"] = shown
        kinds = {relation.line for relation in group}
        if len(kinds) == 1 and first.line:
            entry["line"] = first.line
        if len(group) == 1 and first.step is not None:
            entry["step"] = first.step
        elif any(relation.step is not None for relation in group):
            merged_steps = True
        out_relations.append(entry)

    lines = {key: kind.model_dump(exclude_none=True) for key, kind in model.lines.items()}
    if view.transition:
        for item in [*model.zones, *model.elements]:
            if item.state not in ("moved", "retired") or not item.moves_to:
                continue
            source = representative(item.id) if item.id in elements else item.id
            target = item.moves_to
            target = representative(target) if target in elements else target
            drawable = {e["id"] for e in out_elements}
            if source in drawable and target in drawable:
                out_relations.append(
                    {"from": source, "to": target, "label": "Moves to", "line": MIGRATION_KIND}
                )
                lines.setdefault(
                    MIGRATION_KIND, {"label": "Migration", "tone": "accent", "dash": "dotted"}
                )
    used_kinds = {relation.get("line") for relation in out_relations}
    lines = {key: value for key, value in lines.items() if key in used_kinds}

    if merged_steps:
        notes.append(
            (
                "infra_steps_merged",
                "lines merged at this level carried step numbers; their steps are not drawn",
                "info",
            )
        )

    result = {
        key: value
        for key, value in data.items()
        if key not in ("model", "view")
    }
    result.setdefault("layout", "grid")
    if not result.get("title") and model.title:
        result["title"] = model.title
    if lines:
        result["lines"] = lines
    for entry in out_elements:
        if entry["id"] in view.at:
            entry["at"] = list(view.at[entry["id"]])
    result["elements"] = out_elements
    if nodes:
        result["nodes"] = nodes
    if out_relations:
        result["relations"] = out_relations
    return result, notes


def shown_ids(view_data: dict) -> Set[str]:
    """The model ids a view draws, for the unshown-element check."""
    expanded, _ = expand_view(view_data)
    found = {element["id"] for element in expanded.get("elements", ())}
    found |= {node["id"] for node in expanded.get("nodes", ())}
    return found


# Phase 18 R5: views of one model share their placement.

# The most extra crossing pairs the shared order may cost before a view keeps
# its own placement.
STABLE_CROSSING_ALLOWANCE = 2
_REFERENCES: Dict[Tuple[str, str], Dict[str, Tuple[int, int]]] = {}


def _reference_key(data: dict) -> str:
    import json

    view = dict(data.get("view") or {})
    for name in ("as_of", "transition", "at"):
        view.pop(name, None)
    shown = {k: v for k, v in data.items() if k not in ("view", "title", "caption")}
    return json.dumps([shown, view], sort_keys=True, default=str)


def reference_cells(data: dict) -> Dict[str, Tuple[int, int]]:
    """The cells of the transition view, which holds every state: the shared order.

    Computed once per model and view scope, so a view's result never depends
    on which views of the document come before it.
    """
    import yaml

    import hashlib

    source = _model_source(str(data["model"]).strip())
    # Keyed by the model's text: a new parse of the same model shares the order,
    # and an edited or different model never reuses another one's.
    key = (hashlib.sha256(source.encode("utf-8")).hexdigest(), _reference_key(data))
    if key not in _REFERENCES:
        from docforge.diagrams.model import parse_diagram

        reference = {k: v for k, v in data.items() if k not in ("view",)}
        view = dict(data.get("view") or {})
        view.pop("as_of", None)
        view.pop("at", None)
        view["transition"] = True
        reference["view"] = view
        placed = parse_diagram(yaml.safe_dump(reference, sort_keys=False))
        _REFERENCES[key] = {
            element.id: (int(element.at[0]), int(element.at[1]))
            for element in placed.elements
            if element.at is not None
        }
    return _REFERENCES[key]


def _order_breaks(cells, reference) -> int:
    """Pairs of shared elements whose row or column order differs."""
    shared = sorted(set(cells) & set(reference))

    def sign(value: int) -> int:
        return (value > 0) - (value < 0)

    breaks = 0
    for index, first in enumerate(shared):
        for second in shared[index + 1 :]:
            for axis in (0, 1):
                now = sign(cells[first][axis] - cells[second][axis])
                then = sign(reference[first][axis] - reference[second][axis])
                if now != then:
                    breaks += 1
    return breaks


def _compacted(cells: Dict[str, Tuple[int, int]], spans) -> Dict[str, Tuple[int, int]]:
    """Drop the rows and columns nothing in this view uses, keeping the order."""
    used_rows: Set[int] = set()
    used_columns: Set[int] = set()
    for element, (row, column) in cells.items():
        rows, columns = spans[element]
        used_rows.update(range(row, row + rows))
        used_columns.update(range(column, column + columns))
    row_of = {value: index for index, value in enumerate(sorted(used_rows))}
    column_of = {value: index for index, value in enumerate(sorted(used_columns))}
    return {e: (row_of[r], column_of[c]) for e, (r, c) in cells.items()}


def stable_view(diagram, data: dict):
    """Re-place a view in the shared order unless that costs too many crossings."""
    view = data.get("view") or {}
    if not isinstance(view, dict) or view.get("transition") or view.get("at"):
        return diagram
    if getattr(diagram, "layout", None) != "grid" or not getattr(diagram, "_room", False):
        return diagram
    from docforge.diagrams.model import DiagramError, element_span
    from docforge.diagrams.placement import layout_cost, complete_grid

    try:
        reference = reference_cells(data)
    except DiagramError:
        return diagram
    cells = {e.id: (int(e.at[0]), int(e.at[1])) for e in diagram.elements}
    if not _order_breaks(cells, reference):
        return diagram
    spans = {e.id: element_span(e) for e in diagram.elements}
    shared = {e: reference[e] for e in cells if e in reference}
    pins = _compacted(shared, spans)
    pinned = diagram.model_copy(
        update={
            "elements": [
                e.model_copy(update={"at": list(pins[e.id]) if e.id in pins else None})
                for e in diagram.elements
            ]
        }
    )
    pinned._direction_explicit = getattr(diagram, "_direction_explicit", False)
    try:
        stable = complete_grid(pinned)
    except DiagramError:
        return diagram
    ids = set(cells)
    pairs = [
        (r.from_, r.to)
        for r in diagram.relations
        if r.from_ != r.to and r.from_ in ids and r.to in ids
    ]
    stable_cells = {e.id: (int(e.at[0]), int(e.at[1])) for e in stable.elements}
    if layout_cost(pairs, stable_cells, spans) > layout_cost(
        pairs, cells, spans
    ) + STABLE_CROSSING_ALLOWANCE:
        return diagram
    stable._room = True
    for name in ("_infra_notes",):
        if hasattr(diagram, name):
            setattr(stable, name, getattr(diagram, name))
    return stable
