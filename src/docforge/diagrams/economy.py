"""Text economy for diagrams on a region (diagrams phase 16 R3–R5).

``pills: port`` shows only the port in a technology pill, ``pills: auto``
moves the technology most lines share into the key, and ``port_key: true``
adds a key line that names each port. ``key: auto`` tries the three key
positions and keeps the one that prints the largest text, and ``min_text``
takes the steps an author would take by hand until the smallest text reaches
the target. Every rewrite happens on a copy of the diagram before layout, so
the emitters draw what they are given and default diagrams are untouched.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

# A technology shared by at least this share of the lines that have one moves
# into the key with ``pills: auto``.
COMMON_SHARE = 0.6
KEY_ORDER = ("top-left", "bottom", "right")


def port_of(technology: Optional[str]) -> Optional[str]:
    """The port in a technology: its last token when that is a number."""
    if not technology:
        return None
    tokens = technology.replace("/", " ").split()
    if len(tokens) >= 2 and tokens[-1].isdigit():
        return tokens[-1]
    return None


def protocol_of(technology: str) -> str:
    """The technology without its port ("HTTPS 443" -> "HTTPS")."""
    port = port_of(technology)
    if port is None:
        return technology.strip()
    text = technology.strip()
    return text[: len(text) - len(port)].rstrip(" /")


def pill_modes(diagram) -> Set[str]:
    value = getattr(diagram, "pills", None)
    if value is None or value == "full":
        return set()
    if isinstance(value, str):
        return {value}
    return set(value)


def _technology(relation) -> Optional[str]:
    return (getattr(relation, "technology", None) or "").strip() or None


def common_technology(relations: Sequence) -> Optional[str]:
    """The technology most pill-bearing lines share, when it reaches the share."""
    counted: Dict[str, int] = {}
    order: List[str] = []
    total = 0
    for relation in relations:
        technology = _technology(relation)
        if technology is None or relation.pill is False or (
            isinstance(relation.pill, str) and relation.pill != "port"
        ):
            continue
        total += 1
        if technology not in counted:
            order.append(technology)
        counted[technology] = counted.get(technology, 0) + 1
    if total < 2:
        return None
    best = max(order, key=lambda text: (counted[text], -order.index(text)))
    if counted[best] >= 2 and counted[best] / total >= COMMON_SHARE:
        return best
    return None


def uses_economy(diagram) -> bool:
    return bool(
        pill_modes(diagram)
        or getattr(diagram, "port_key", False)
        or any(getattr(r, "pill", None) == "port" for r in getattr(diagram, "relations", ()))
    )


def effective_diagram(diagram):
    """The diagram with its pill fields applied to the relations.

    Returns the same object when no phase 16 pill field is used. The key
    lines the rewrite needs ("Unlabelled lines: HTTPS 443", the port key) are
    kept on the copy as ``_key_notes`` for the key builder.
    """
    if not hasattr(diagram, "relations") or not uses_economy(diagram):
        return diagram
    modes = pill_modes(diagram)
    common = common_technology(diagram.relations) if "auto" in modes else None
    relations = []
    hidden = False
    for relation in diagram.relations:
        technology = _technology(relation)
        pill = relation.pill
        if pill is False or (isinstance(pill, str) and pill != "port"):
            relations.append(relation)
            continue
        if common is not None and technology == common:
            relations.append(relation.model_copy(update={"pill": False}))
            hidden = True
            continue
        if pill == "port" or "port" in modes:
            port = port_of(technology)
            relations.append(
                relation.model_copy(update={"pill": port or technology or False})
                if technology
                else relation.model_copy(update={"pill": None})
            )
            continue
        relations.append(relation)
    notes: List[str] = []
    if hidden:
        notes.append(f"Unlabelled lines: {common}")
    if getattr(diagram, "port_key", False):
        ports: Dict[str, str] = {}
        for relation in diagram.relations:
            technology = _technology(relation)
            port = port_of(technology)
            if port and port not in ports:
                ports[port] = protocol_of(technology)
        if ports:
            notes.append("Ports: " + " · ".join(f"{p} {name}" for p, name in ports.items()))
    copy = diagram.model_copy(update={"relations": relations, "pills": None, "port_key": False})
    copy._key_notes = tuple(notes)
    copy._room = True
    for name in ("_direction_explicit", "_plain_boundaries", "_room"):
        if hasattr(diagram, name):
            setattr(copy, name, getattr(diagram, name))
    return copy


def key_notes(diagram) -> Tuple[str, ...]:
    return tuple(getattr(diagram, "_key_notes", ()) or ())


@dataclass
class Economy:
    """What :func:`economise` did: the diagram to draw, its steps and its size."""

    diagram: object
    steps: List[str] = field(default_factory=list)
    reached: Optional[float] = None
    target: Optional[float] = None


def _set(diagram, **update):
    copy = diagram.model_copy(update=update)
    for name in ("_direction_explicit", "_plain_boundaries", "_key_notes", "_room"):
        if hasattr(diagram, name):
            setattr(copy, name, getattr(diagram, name))
    return copy


def without_region(diagram):
    """Drop ``min_text`` and settle ``key: auto`` when no region is known."""
    update = {"min_text": None}
    if "key" in type(diagram).model_fields:
        update["key"] = "bottom" if diagram.key == "auto" else diagram.key
    return diagram.model_copy(update=update)


def _fields(diagram) -> set:
    return set(type(diagram).model_fields)


def economise(diagram, region, size: Callable[[object], float]) -> Economy:
    """Resolve ``key: auto`` and reach ``min_text`` on a region (R3, R4).

    ``size`` returns the smallest printed text of a candidate on the region.
    The author's explicit ``spacing``, ``key`` and ``pills`` are never changed.
    """
    target = getattr(diagram, "min_text", None)
    explicit = set(getattr(diagram, "model_fields_set", set()))
    current = _set(diagram, min_text=None)
    result = Economy(current, target=target)

    def best_key(candidate):
        best: Optional[Tuple[float, object]] = None
        for position in KEY_ORDER:
            trial = _set(candidate, key=position)
            printed = size(trial)
            if best is None or printed > best[0] + 1e-9:
                best = (printed, trial)
        return best[1], best[0]

    if getattr(current, "key", None) == "auto":
        current, reached = best_key(current)
    else:
        reached = size(current) if target else None
    result.diagram, result.reached = current, reached
    if not target or reached >= target - 1e-9:
        return result

    steps: List[Tuple[str, Callable]] = []
    fields = _fields(current)
    if "spacing" in fields and "spacing" not in explicit and current.spacing != "compact":
        steps.append(("spacing: compact", lambda d: (_set(d, spacing="compact"), None)))
    if "key" in fields and "key" not in explicit:
        steps.append(("key: auto", lambda d: best_key(d)))
    if "wrap" in fields and "wrap" not in explicit:
        wrapped = _best_wrap(current, size, target)
        if wrapped is not None:
            steps.append((f"wrap: {wrapped[0].wrap}", lambda d: wrapped))
    if "pills" not in explicit and getattr(current, "relation_labels", "") == "technology":
        steps.append(("pills: port", lambda d: (_set(d, pills="port"), None)))
        steps.append(("pills: auto", lambda d: (_set(d, pills=["auto", "port"]), None)))
    for label, step in steps:
        current, printed = step(current)
        reached = printed if printed is not None else size(current)
        result.steps.append(label)
        result.diagram, result.reached = current, reached
        if reached >= target - 1e-9:
            break
    return result


def _best_wrap(diagram, size: Callable[[object], float], target: float):
    """The widest wrap of a capability map that reaches ``target``, else the best.

    Fewer level 1 columns per row make a wide map taller and narrower, which a
    landscape slide often prints larger. ``None`` when no wrap prints larger.
    """
    from docforge.diagrams.capability import capability_columns

    count = len(capability_columns(diagram))
    best = None
    baseline = size(diagram)
    for per_row in range(count - 1, 0, -1):
        trial = _set(diagram, wrap=per_row)
        printed = size(trial)
        if best is None or printed > best[1] + 1e-9:
            best = (trial, printed)
        if printed >= target - 1e-9:
            return trial, printed
    if best is None or best[1] <= baseline + 1e-9:
        return None
    return best
