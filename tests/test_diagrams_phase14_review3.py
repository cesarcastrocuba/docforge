"""Diagrams phase 14 review 3: repairs, frame headers and gating.

The independent review found that the cloud repair pass replaced relations with
copies of others, that the line-kind key and its warning escaped the phase 13/14
gate, that a compact frame header was measured at the column width but drawn at
the frame width, that classic/outline reserved one header line and drew two, and
that a cleared header could be moved outside its frame while a route left the
canvas.
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest
import yaml

from docforge.diagrams import parse_diagram
from docforge.diagrams.layout import (
    build_scene,
    frame_label_rect,
    line_points,
    uses_new_layout,
)
from docforge.diagrams.model import DiagramError
from docforge.diagrams.validate import check_diagram, check_diagram_source

PHASE13 = Path(__file__).parent / "fixtures" / "diagrams" / "phase13"
PHASE14 = Path(__file__).parent / "fixtures" / "diagrams" / "phase14"
ALLOWED_CLOUD_TYPES = frozenset({"c4-context", "c4-container", "deployment"})
REGION = (864.0, 356.4)


def _fixtures():
    return sorted(PHASE13.glob("*.yaml")) + sorted(PHASE14.glob("*.yaml"))


def _styles(diagram):
    declared = getattr(diagram, "style", "classic")
    styles = [declared]
    for style in ("classic", "outline", "cloud"):
        if style == declared:
            continue
        if style == "cloud" and getattr(diagram, "type", "") not in ALLOWED_CLOUD_TYPES:
            continue
        styles.append(style)
    return styles


def _variant(diagram, style):
    if style == getattr(diagram, "style", "classic"):
        return diagram
    return diagram.model_copy(update={"style": style})


def _fuzz_diagrams():
    """A small deterministic fuzz of default (no phase 13/14 feature) diagrams."""
    words = (
        "Ledger Parcel Kiosk Archive Router Planner Gateway Scanner Sorter "
        "Catalogue Index Billing Notify Search Depot Hub Shops Carriers Metrics Audit"
    ).split()
    techs = ["Go", "Kafka", "PostgreSQL", "HTTPS", "Redis", None]
    diagrams = []
    for seed in range(36):
        rng = random.Random(seed + 9000)
        kind = rng.choice(["deployment", "c4-container", "c4-context"])
        style = rng.choice(["classic", "outline", "cloud", None])
        rows, columns = rng.randint(1, 3), rng.randint(2, 3)
        cells = [(row, column) for row in range(rows) for column in range(columns)]
        rng.shuffle(cells)
        count = rng.randint(2, min(len(cells), 6))
        elements = []
        for index in range(count):
            element = {
                "id": f"e{index}",
                "kind": rng.choice(["container", "database", "system", "person"]),
                "label": " ".join(rng.sample(words, rng.randint(1, 3))),
                "at": list(cells[index]),
            }
            technology = rng.choice(techs)
            if technology:
                element["technology"] = technology
            elements.append(element)
        ids = [element["id"] for element in elements]
        frames = []
        if rng.random() < 0.6 and count >= 2:
            pool = ids[:]
            rng.shuffle(pool)
            take = pool[: rng.randint(1, max(1, len(pool) // 2))]
            frames = [
                {
                    "id": "f0",
                    "label": " ".join(rng.sample(words, 2)),
                    "contains": take,
                }
            ]
            if rng.random() < 0.5:
                frames[0]["technology"] = rng.choice([t for t in techs if t])
        relations = []
        pairs = set()
        for _ in range(rng.randint(1, count + 1)):
            source, target = rng.sample(ids, 2)
            if (source, target) in pairs:
                continue
            pairs.add((source, target))
            relation = {
                "from": source,
                "to": target,
                "label": " ".join(rng.sample(words, rng.randint(1, 3))),
            }
            technology = rng.choice([t for t in techs if t])
            if technology:
                relation["technology"] = technology
            relations.append(relation)
        data = {
            "type": kind,
            "title": " ".join(rng.sample(words, 2)),
            "layout": "grid",
            "elements": elements,
            "relations": relations,
        }
        if style:
            data["style"] = style
        if frames:
            if kind == "deployment":
                data["nodes"] = frames
            else:
                for frame in frames:
                    frame.pop("technology", None)
                data["boundaries"] = frames
        diagrams.append(data)
    return diagrams


def _scene_for_data(data):
    return parse_diagram(yaml.safe_dump(data, sort_keys=False))


# 1. The cloud repair pass keeps every relation, exactly once.


@pytest.mark.parametrize("path", _fixtures(), ids=lambda path: path.name)
def test_every_relation_is_drawn_exactly_once(path: Path):
    diagram = parse_diagram(path.read_text(encoding="utf-8"))
    for style in _styles(diagram):
        scene = build_scene(_variant(diagram, style), caption=False)
        expected = {}
        for relation in diagram.relations:
            key = (relation.from_, relation.to)
            expected[key] = expected.get(key, 0) + 1
        drawn = {}
        for line in scene.lines:
            key = (line.source, line.target)
            drawn[key] = drawn.get(key, 0) + 1
        assert drawn == expected, (path.name, style)


@pytest.mark.parametrize("data", _fuzz_diagrams(), ids=lambda data: data["title"])
def test_every_generated_relation_is_drawn_exactly_once(data):
    diagram = _scene_for_data(data)
    scene = build_scene(diagram, caption=False)
    expected = {}
    for relation in diagram.relations:
        key = (relation.from_, relation.to)
        expected[key] = expected.get(key, 0) + 1
    drawn = {}
    for line in scene.lines:
        key = (line.source, line.target)
        drawn[key] = drawn.get(key, 0) + 1
    assert drawn == expected


def test_cloud_repair_keeps_every_relation():
    diagram = parse_diagram(
        (PHASE14 / "review3" / "cloud-repair.yaml").read_text(encoding="utf-8")
    )
    scene = build_scene(diagram, caption=False)
    expected = {}
    for relation in diagram.relations:
        key = (relation.from_, relation.to)
        expected[key] = expected.get(key, 0) + 1
    drawn = {}
    for line in scene.lines:
        key = (line.source, line.target)
        drawn[key] = drawn.get(key, 0) + 1
    assert drawn == expected


# 2. The line-kind key wraps only for a phase 13/14 diagram.


def _line_kind_source(**fields) -> str:
    extra = "".join(f"{key}: {value}\n" for key, value in fields.items())
    return (
        "type: deployment\n"
        "title: Key wrap\n"
        "style: cloud\n"
        "layout: grid\n"
        f"{extra}"
        "lines:\n"
        "  audit:\n"
        "    label: An audit trail that is written by every gateway on the bus, "
        "kept for seven years and replayed by the compliance service\n"
        "    tone: accent\n"
        "elements:\n"
        "  - {id: a, kind: container, label: Scanner, technology: Barcode, at: [0, 0]}\n"
        "  - {id: b, kind: container, label: Sorter, technology: Conveyor, at: [1, 0]}\n"
        "relations:\n"
        "  - {from: a, to: b, label: Sends, technology: HTTPS, line: audit}\n"
    )


def test_default_line_kind_key_keeps_one_line():
    diagram = parse_diagram(_line_kind_source())
    assert not uses_new_layout(diagram)
    scene = build_scene(diagram, caption=False)
    item = next(item for item in scene.legend.items if item.line is not None)
    assert len(item.text) == 1


def test_phase13_line_kind_key_wraps():
    diagram = parse_diagram(_line_kind_source(**{"relation_labels": "hidden"}))
    assert uses_new_layout(diagram)
    scene = build_scene(diagram, caption=False)
    item = next(item for item in scene.legend.items if item.line is not None)
    assert len(item.text) > 1


# 3. The indistinct line-kind warning stays a phase 13/14 diagnostic.


def test_indistinct_line_kind_is_not_reported_on_a_default_diagram():
    source = _line_kind_source().replace("tone: accent", "tone: muted")
    rules = [problem.rule for problem in check_diagram_source(source)]
    assert "diagram_line_kind_indistinct" not in rules


def test_indistinct_line_kind_is_reported_once_the_new_layout_is_used():
    source = _line_kind_source(**{"relation_labels": "hidden"}).replace(
        "tone: accent", "tone: muted"
    )
    rules = [problem.rule for problem in check_diagram_source(source)]
    assert "diagram_line_kind_indistinct" in rules


# 4. A compact cloud header is measured at the width it is drawn.


def _frame_box_gaps(scene):
    gaps = []
    for frame in scene.frames:
        for box in scene.boxes:
            if box.y + box.h <= frame.y + 0.01 and (
                box.x < frame.x + frame.w and frame.x < box.x + box.w
            ):
                gaps.append((frame.id, box.id, frame.y - (box.y + box.h)))
    return gaps


def test_compact_cloud_header_is_measured_at_the_drawn_frame_width():
    source = (PHASE14 / "review3-header-fit.yaml").read_text(encoding="utf-8")
    for variant in (
        source,
        source.replace("at: [0, 0]}", "at: [0, 0], size: small}"),
    ):
        diagram = parse_diagram(variant)
        scene = build_scene(diagram, caption=False)
        frame = next(item for item in scene.frames if item.id == "f")
        label = frame_label_rect(frame)
        assert label[0] >= frame.x and label[0] + label[2] <= frame.x + frame.w
        for frame_id, box_id, gap in _frame_box_gaps(scene):
            assert gap >= 8.0, (frame_id, box_id, gap)
        rules = [problem.rule for problem in check_diagram(diagram)]
        assert "diagram_label_overlap" not in rules


@pytest.mark.parametrize("path", _fixtures(), ids=lambda path: path.name)
def test_every_frame_keeps_eight_points_above_the_box_above(path: Path):
    diagram = parse_diagram(path.read_text(encoding="utf-8"))
    for style in _styles(diagram):
        for region in (None, REGION):
            scene = build_scene(
                _variant(diagram, style),
                caption=False,
                **({"region": region} if region else {}),
            )
            for frame_id, box_id, gap in _frame_box_gaps(scene):
                assert gap >= 8.0 - 0.01, (path.name, style, frame_id, box_id, gap)


# 5. Classic and outline reserve the wrapped compact header they draw.


@pytest.mark.parametrize("path", _fixtures(), ids=lambda path: path.name)
def test_no_fixture_header_covers_a_box_in_any_style(path: Path):
    diagram = parse_diagram(path.read_text(encoding="utf-8"))
    for style in _styles(diagram):
        scene = build_scene(_variant(diagram, style), caption=False)
        for frame in scene.frames:
            label = frame_label_rect(frame)
            if label is None:
                continue
            for box in scene.boxes:
                assert not (
                    label[0] < box.x + box.w
                    and box.x < label[0] + label[2]
                    and label[1] < box.y + box.h
                    and box.y < label[1] + label[3]
                ), (path.name, style, frame.id, box.id)


@pytest.mark.parametrize("path", _fixtures(), ids=lambda path: path.name)
def test_every_fixture_checks_without_an_error_in_any_style(path: Path):
    diagram = parse_diagram(path.read_text(encoding="utf-8"))
    for style in _styles(diagram):
        errors = [
            (problem.rule, problem.message)
            for problem in check_diagram(_variant(diagram, style))
            if problem.severity == "error"
        ]
        assert errors == [], (path.name, style, errors)


# 6. A header always stays inside its frame and no route leaves the canvas.


@pytest.mark.parametrize("path", _fixtures(), ids=lambda path: path.name)
def test_every_header_stays_inside_its_frame(path: Path):
    diagram = parse_diagram(path.read_text(encoding="utf-8"))
    for style in _styles(diagram):
        for region in (None, REGION):
            scene = build_scene(
                _variant(diagram, style),
                caption=False,
                **({"region": region} if region else {}),
            )
            for frame in scene.frames:
                label = frame_label_rect(frame)
                if label is None:
                    continue
                assert label[0] >= frame.x - 0.01
                assert label[1] >= frame.y - 0.01
                assert label[0] + label[2] <= frame.x + frame.w + 0.01
                assert label[1] + label[3] <= frame.y + frame.h + 0.01


@pytest.mark.parametrize("data", _fuzz_diagrams(), ids=lambda data: data["title"])
def test_every_generated_header_stays_inside_its_frame_and_canvas(data):
    diagram = _scene_for_data(data)
    scene = build_scene(diagram, caption=False)
    for frame in scene.frames:
        label = frame_label_rect(frame)
        if label is None:
            continue
        assert label[0] >= frame.x - 0.01
        assert label[1] >= frame.y - 0.01
        assert label[0] + label[2] <= frame.x + frame.w + 0.01
        assert label[1] + label[3] <= frame.y + frame.h + 0.01
    for line in scene.lines:
        for x, y in line_points(line):
            assert -0.01 <= x <= scene.width + 0.01
            assert -0.01 <= y <= scene.height + 0.01


def test_nested_headers_are_cleared_inside_their_frames():
    diagram = parse_diagram(
        (PHASE14 / "review3-header-clear.yaml").read_text(encoding="utf-8")
    )
    for style in ("cloud", "classic", "outline"):
        scene = build_scene(
            _variant(diagram, style), caption=False, region=REGION
        )
        for frame in scene.frames:
            label = frame_label_rect(frame)
            assert label[0] >= frame.x - 0.01
            assert label[0] + label[2] <= frame.x + frame.w + 0.01
        for line in scene.lines:
            for x, y in line_points(line):
                assert -0.01 <= x <= scene.width + 0.01
                assert -0.01 <= y <= scene.height + 0.01


# 7. The frames field only applies where it changes something.


def test_frames_field_is_rejected_for_a_classic_c4_diagram():
    source = (
        "type: c4-container\n"
        "title: Frames\n"
        "frames: normal\n"
        "elements:\n"
        "  - {id: a, kind: container, label: A, at: [0, 0]}\n"
    )
    with pytest.raises(DiagramError, match="frames"):
        parse_diagram(source)


def test_frames_field_is_accepted_for_a_cloud_c4_diagram():
    source = (
        "type: c4-container\n"
        "title: Frames\n"
        "style: cloud\n"
        "frames: normal\n"
        "elements:\n"
        "  - {id: a, kind: container, label: A, at: [0, 0]}\n"
    )
    assert parse_diagram(source).frames == "normal"


def test_cloud_normal_frames_keep_a_gap_above_the_box():
    diagram = parse_diagram(
        (PHASE14 / "r4-compact-frames.yaml").read_text(encoding="utf-8")
    )
    normal = diagram.model_copy(update={"frames": "normal"})
    scene = build_scene(normal, caption=False)
    for frame_id, box_id, gap in _frame_box_gaps(scene):
        assert gap >= 8.0, (frame_id, box_id, gap)
