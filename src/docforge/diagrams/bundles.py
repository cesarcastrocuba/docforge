"""Lines drawn like by hand (diagrams phase 18 R1–R2).

``bundles: auto`` gathers three or more lines that leave one side of a box in
the same direction into one trunk that splits at a junction dot near the
targets, as a careful hand-drawn view does. ``merge_reverse: true`` draws a
request and its reply between the same two boxes as one arrow from the side
that starts the exchange, labelled with both.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Optional, Tuple

MIN_BUNDLE = 3
BRANCH_GAP = 16.0
TRUNK_MIN = 8.0
JUNCTION_R = 2.5
DEFAULT_STROKE = "#605E5C"
OPPOSITE = {"down": "up", "up": "down", "left": "right", "right": "left"}


def _extent(box, cloud: bool) -> Tuple[float, float, float, float]:
    """(left, top, right, bottom) a line must clear: the icon and label in cloud style."""
    if cloud:
        from docforge.diagrams.cloud import cloud_element_obstacles

        rects = cloud_element_obstacles(box)
        return (
            min(r[0] for r in rects),
            min(r[1] for r in rects),
            max(r[0] + r[2] for r in rects),
            max(r[1] + r[3] for r in rects),
        )
    return (box.x, box.y, box.x + box.w, box.y + box.h)


def _entry(box, cloud: bool) -> Tuple[float, float, float, float]:
    """(left, top, right, bottom) a line attaches to: the icon in cloud style."""
    if cloud:
        from docforge.diagrams.cloud import cloud_element_obstacles

        x, y, w, h = cloud_element_obstacles(box)[0]
        return (x, y, x + w, y + h)
    return (box.x, box.y, box.x + box.w, box.y + box.h)


def _crosses(p, q, rect) -> bool:
    """True when an axis-aligned segment runs through the inside of a box."""
    left, top, right, bottom = rect[0] + 0.5, rect[1] + 0.5, rect[2] - 0.5, rect[3] - 0.5
    if abs(p[0] - q[0]) < 0.5:  # vertical
        lo, hi = sorted((p[1], q[1]))
        return left < p[0] < right and lo < bottom and hi > top
    lo, hi = sorted((p[0], q[0]))
    return top < p[1] < bottom and lo < right and hi > left


def _side(source, target) -> Optional[str]:
    """Which way a target lies from its source, when it clears it on one axis."""
    if target[1] >= source[3]:
        return "down"
    if target[3] <= source[1]:
        return "up"
    if target[0] >= source[2]:
        return "right"
    if target[2] <= source[0]:
        return "left"
    return None


def bundle_lines(scene, diagram):
    """Rewrite three or more lines from one box toward one side into a trunk."""
    if getattr(diagram, "bundles", "none") != "auto":
        return scene
    cloud = getattr(diagram, "style", None) == "cloud"
    opted_out = {
        (relation.from_, relation.to)
        for relation in getattr(diagram, "relations", ())
        if getattr(relation, "bundle", True) is False
    }
    boxes = {box.id: box for box in scene.boxes}
    extents = {box_id: _extent(box, cloud) for box_id, box in boxes.items()}
    from docforge.diagrams.layout import frame_label_rect

    # A trunk or branch may not run through a frame's header text either.
    headers = []
    for frame in scene.frames:
        rect = frame_label_rect(frame)
        if rect is not None:
            headers.append((rect[0], rect[1], rect[0] + rect[2], rect[1] + rect[3]))
    groups: Dict[Tuple[str, str, str], List[int]] = {}
    for index, line in enumerate(scene.lines):
        if (line.source, line.target) in opted_out or line.bidirectional or line.marker:
            continue
        if line.source not in boxes or line.target not in boxes:
            continue
        side = _side(extents[line.source], extents[line.target])
        if side is not None:
            groups.setdefault(("out", line.source, side), []).append(index)
            # Seen from the target, the lines arrive on the opposite side.
            groups.setdefault(("in", line.target, OPPOSITE[side]), []).append(index)

    lines = list(scene.lines)
    junctions = []
    bundled: List[Tuple[Tuple[Tuple[str, str], ...], Tuple[str, str]]] = []
    taken: set = set()
    # Fan-outs first, then fan-ins, each in document order; a line joins one bundle.
    for (end, hub, side), members in sorted(
        groups.items(), key=lambda item: (item[0][0] != "out", min(item[1]))
    ):
        members = [i for i in members if i not in taken]
        if len(members) < MIN_BUNDLE:
            continue
        vertical = side in ("down", "up")
        sign = 1.0 if side in ("down", "right") else -1.0
        own = extents[hub]
        anchor = _entry(boxes[hub], cloud)
        far = (lambda i: lines[i].target) if end == "out" else (lambda i: lines[i].source)
        entries = {i: _entry(boxes[far(i)], cloud) for i in members}
        # The edge of each far end that faces the hub: a target's icon, or a
        # source's whole extent, since a line leaves under its label.
        faces = entries if end == "out" else {i: extents[far(i)] for i in members}
        if vertical:
            base = (anchor[0] + anchor[2]) / 2.0
            start = own[3] if sign > 0 else own[1]
            near = [(e[1] if sign > 0 else e[3]) for e in faces.values()]
        else:
            base = (anchor[1] + anchor[3]) / 2.0
            start = own[2] if sign > 0 else own[0]
            near = [(e[0] if sign > 0 else e[2]) for e in faces.values()]
        closest = min(near) if sign > 0 else max(near)
        # Split halfway down the gap, but leave the branches room for an arrowhead.
        split = start + (closest - start) / 2.0
        if sign * (closest - split) < BRANCH_GAP:
            split = closest - sign * BRANCH_GAP
        if sign * (split - start) < TRUNK_MIN:
            continue
        rewritten = []
        clear = True
        for index in members:
            line = lines[index]
            entry = entries[index]
            if end == "in":
                # A source leaves from the edge of its whole extent (icon and label).
                entry = (
                    (entry[0], extents[line.source][1], entry[2], extents[line.source][3])
                    if vertical
                    else (extents[line.source][0], entry[1], extents[line.source][2], entry[3])
                )
            if vertical:
                centre = (entry[0] + entry[2]) / 2.0
                tip = (centre, entry[1] if sign > 0 else entry[3])
                origin, junction, turn = (base, start), (base, split), (centre, split)
            else:
                centre = (entry[1] + entry[3]) / 2.0
                tip = (entry[0] if sign > 0 else entry[2], centre)
                origin, junction, turn = (start, base), (split, base), (split, centre)
            path = [origin, junction]
            if abs(turn[0] - junction[0]) >= 0.5 or abs(turn[1] - junction[1]) >= 0.5:
                path.append(turn)
            path.append(tip)
            if end == "in":
                path.reverse()  # drawn from each source into the shared trunk
            for p, q in zip(path, path[1:]):
                for box_id, rect in extents.items():
                    if box_id in (line.source, line.target):
                        continue
                    if _crosses(p, q, rect):
                        clear = False
                if any(_crosses(p, q, rect) for rect in headers):
                    clear = False
            rewritten.append(
                replace(
                    line,
                    x1=path[0][0],
                    y1=path[0][1],
                    x2=path[-1][0],
                    y2=path[-1][1],
                    points=tuple(path[1:-1]),
                    glued=False,
                    free=True,
                )
            )
        if not clear:
            continue
        for index, line in zip(members, rewritten):
            lines[index] = line
        taken.update(members)
        # The member whose branch runs straight on from the trunk carries the
        # bundle's one pill when every member says the same thing.
        straight = min(
            members,
            key=lambda i: abs(
                ((entries[i][0] + entries[i][2]) if vertical else (entries[i][1] + entries[i][3])) / 2.0
                - base
            ),
        )
        bundled.append(
            (tuple((lines[i].source, lines[i].target) for i in members), (lines[straight].source, lines[straight].target))
        )
        stroke = lines[members[0]].stroke or DEFAULT_STROKE
        junctions.append((*((base, split) if vertical else (split, base)), stroke))

    if not junctions:
        return scene
    from docforge.diagrams.layout import SceneCircle

    scene.lines = lines
    scene.bundles = bundled
    scene.circles = list(scene.circles) + [
        SceneCircle(cx=x, cy=y, r=JUNCTION_R, fill=stroke, stroke=stroke)
        for x, y, stroke in junctions
    ]
    return scene


def merged_reverse(diagram):
    """Join a relation and its reverse into one annotated arrow (R2)."""
    if not getattr(diagram, "merge_reverse", False) or not hasattr(diagram, "relations"):
        return diagram
    relations = list(diagram.relations)
    used = set()
    merged = []
    for index, relation in enumerate(relations):
        if index in used:
            continue
        partner = None
        for other_index in range(index + 1, len(relations)):
            other = relations[other_index]
            if other_index in used:
                continue
            if (
                other.from_ == relation.to
                and other.to == relation.from_
                and getattr(other, "line", None) == getattr(relation, "line", None)
                and not relation.bidirectional
                and not other.bidirectional
            ):
                partner = other_index
                break
        if partner is None:
            merged.append(relation)
            continue
        used.add(partner)
        other = relations[partner]
        # The pill says which part is the reply, so the one arrow still reads
        # as a request and its response.
        technologies = [t for t in (relation.technology, other.technology) if t]
        technology = relation.technology
        if len(set(technologies)) == 2:
            technology = f"{technologies[0]} / reply {technologies[1]}"
        elif technologies:
            technology = f"{technologies[0]} + reply"
        # One arrow from the side that starts the exchange, annotated with the
        # request and the reply, as the Azure Well-Architected guide prefers to
        # a double-headed arrow.
        update = {
            "technology": technology,
            "label": relation.label
            if relation.label == other.label
            else f"{relation.label} / reply: {other.label}",
        }
        pills = [p for p in (relation.pill, other.pill) if isinstance(p, str)]
        if pills:
            update["pill"] = " / ".join(dict.fromkeys(pills))
        merged.append(relation.model_copy(update=update))
    copy = diagram.model_copy(update={"relations": merged, "merge_reverse": False})
    for name in ("_direction_explicit", "_plain_boundaries", "_key_notes", "_room"):
        if hasattr(diagram, name):
            setattr(copy, name, getattr(diagram, name))
    return copy


def shared_pill_diagram(scene, diagram):
    """Keep one pill per bundle whose lines all carry the same technology."""
    bundled = getattr(scene, "bundles", None)
    if not bundled or not hasattr(diagram, "relations"):
        return diagram
    from docforge.diagrams.layout import relation_pill_text

    silenced = set()
    for pairs, keeper in bundled:
        members = [r for r in diagram.relations if (r.from_, r.to) in pairs]
        texts = {relation_pill_text(r) for r in members}
        if len(texts) == 1 and None not in texts:
            silenced |= set(pairs) - {keeper}
    if not silenced:
        return diagram
    relations = [
        r.model_copy(update={"pill": False}) if (r.from_, r.to) in silenced else r
        for r in diagram.relations
    ]
    copy = diagram.model_copy(update={"relations": relations})
    for name in ("_direction_explicit", "_plain_boundaries", "_key_notes", "_room"):
        if hasattr(diagram, name):
            setattr(copy, name, getattr(diagram, name))
    return copy
