"""Tests for the capability-map document type and its diagram."""

from __future__ import annotations

import shutil

import csv
from pathlib import Path

import pytest
from pydantic import ValidationError

from docforge import api
from docforge.diagrams import (
    build_capability_scene,
    build_scene,
    check_diagram_source,
    diagram_to_yaml,
    diagram_visible_text,
    parse_diagram,
    scene_to_svg,
)
from docforge.diagrams.capability import CapabilityDiagram
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import (
    clear_cache,
    doc_types,
    frontmatter_model,
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.capability_map import (
    CapabilityMapFields,
    check_capability_map,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

HEADER = ["id", "name", "level", "parent", "heat", "owner", "applications"]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _write_draft(
    root: Path,
    rows: list[list[str]],
    *,
    language: str = "en",
    body: str = "# Purpose and Scope {#sec-purpose_and_scope}\n\nText.\n",
    markers: str = "",
) -> Path:
    data = root / "data"
    data.mkdir(parents=True)
    with (data / "capabilities.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        writer.writerows(rows)
    draft = root / "draft.md"
    draft.write_text(
        "---\n"
        'title: "Capability map test"\n'
        'doc_type: "capability-map"\n'
        'scope: "Test scope"\n'
        'heat: "maturity"\n'
        f'language: "{language}"\n'
        'date: "2026-11-22"\n'
        "data:\n"
        '  capabilities: "data/capabilities.csv"\n'
        "---\n\n"
        f"{body}{markers}",
        encoding="utf-8",
    )
    return draft


def _report(ir, root: Path) -> ValidationReport:
    report = ValidationReport(target_path=ir.source_file, is_valid=True)
    check_capability_map(ir, root, report)
    return report


def test_discovery_and_fields():
    assert pack_for("capability-map").name == "architecture"
    assert "capability-map" in doc_types()

    fields = pack_fields("capability-map")
    assert fields is CapabilityMapFields

    model = frontmatter_model("capability-map")
    assert {"title", "scope", "heat", "data"} <= set(model.model_fields)

    instance = model.model_validate(
        {
            "title": "Capability map",
            "doc_type": "capability-map",
            "scope": "Retail",
            "heat": "importance",
        }
    )
    assert instance.scope == "Retail"
    assert instance.heat == "importance"

    with pytest.raises(ValidationError):
        CapabilityMapFields.model_validate({"heat": "popularity"})
    with pytest.raises(ValidationError):
        CapabilityMapFields.model_validate({"unknown": "value"})


@pytest.mark.parametrize("language", ["en", "es"])
def test_scaffold_validates(tmp_path: Path, language: str):
    created = create_document_scaffold(
        tmp_path, "retail-capabilities", doc_type="capability-map", language=language
    )
    draft = created[0]
    ir = parse_draft_markdown(draft, root=tmp_path)

    report = LongDocValidator().validate(ir, tmp_path)
    check_capability_map(ir, tmp_path, report)

    assert [issue for issue in report.issues if issue.level == "error"] == []
    assert report.is_valid
    assert "<!-- capability-map -->" not in ir.markdown_content


def test_preprocessor_expands_map_and_definitions_in_english(tmp_path: Path):
    draft = _write_draft(
        tmp_path,
        [
            ["commerce", "Commerce", "1", "", "5", "Ana Torres", "CRM; ERP"],
            ["checkout", "Checkout", "2", "commerce", "4", "Liam Chen", "Web Store"],
            ["payment", "Payment", "3", "checkout", "5", "Liam Chen", "Gateway"],
        ],
        body="# Capability Map {#sec-capability_map}\n\n<!-- capability-map -->\n",
        markers="\n# Capability Definitions {#sec-capability_definitions}\n\n"
        "<!-- capability-definitions -->\n",
    )
    ir = parse_draft_markdown(draft, root=tmp_path)
    content = ir.markdown_content

    assert "<!-- capability-map -->" not in content
    assert "type: capability-map" in content
    assert "id: fig-capability-map" in content
    assert content.count("capabilities:") == 1

    assert "<!-- capability-definitions -->" not in content
    assert "| Level | ID | Capability | Parent | Heat | Owner | Applications |" in content
    assert "| 1 | commerce | Commerce | — | 5 | Ana Torres | CRM, ERP |" in content
    assert "| 3 | payment | Payment | Checkout | 5 | Liam Chen | Gateway |" in content
    assert "| Level | Capabilities | Average heat |" in content
    assert "| 1 | 1 | 5.0 |" in content
    assert "| 3 | 1 | 5.0 |" in content


def test_preprocessor_formats_numbers_in_spanish(tmp_path: Path):
    draft = _write_draft(
        tmp_path,
        [
            ["commerce", "Comercio", "1", "", "5", "Ana Torres", "CRM"],
            ["checkout", "Pago", "2", "commerce", "4", "Liam Chen", "Web"],
        ],
        language="es",
        body="# Mapa de Capacidades {#sec-capability_map}\n\n<!-- capability-map -->\n",
        markers="\n# Definición de Capacidades {#sec-capability_definitions}\n\n"
        "<!-- capability-definitions -->\n",
    )
    ir = parse_draft_markdown(draft, root=tmp_path)
    content = ir.markdown_content

    assert "| Nivel | ID | Capacidad | Capacidad superior | Calor | Responsable | Aplicaciones |" in content
    assert "| Nivel | Capacidades | Calor medio |" in content
    assert "| 1 | 1 | 5,0 |" in content
    assert "| 2 | 1 | 4,0 |" in content


def test_check_capability_parent_unknown(tmp_path: Path):
    draft = _write_draft(
        tmp_path,
        [["child", "Child", "2", "missing", "3", "Ana Torres", "CRM"]],
    )
    ir = parse_draft_markdown(draft, root=tmp_path)
    report = _report(ir, tmp_path)

    assert not report.is_valid
    assert "capability_parent_unknown" in [issue.rule for issue in report.issues]


def test_check_capability_level_invalid(tmp_path: Path):
    draft = _write_draft(
        tmp_path,
        [
            ["root", "Root", "1", "", "3", "Ana Torres", "CRM"],
            ["bad-level", "Bad level", "4", "root", "3", "Ana Torres", "CRM"],
            ["skipped", "Skipped level", "3", "root", "3", "Ana Torres", "CRM"],
            ["orphan", "Orphan", "2", "", "3", "Ana Torres", "CRM"],
        ],
    )
    ir = parse_draft_markdown(draft, root=tmp_path)
    report = _report(ir, tmp_path)

    assert not report.is_valid
    issues = [issue for issue in report.issues if issue.rule == "capability_level_invalid"]
    assert len(issues) == 3


def test_check_capability_heat_range(tmp_path: Path):
    draft = _write_draft(
        tmp_path,
        [
            ["root", "Root", "1", "", "0", "Ana Torres", "CRM"],
            ["child", "Child", "2", "root", "6", "Ana Torres", "CRM"],
        ],
    )
    ir = parse_draft_markdown(draft, root=tmp_path)
    report = _report(ir, tmp_path)

    assert not report.is_valid
    issues = [issue for issue in report.issues if issue.rule == "capability_heat_range"]
    assert len(issues) == 2


def test_check_capability_map_clean_draft_has_no_errors(tmp_path: Path):
    draft = _write_draft(
        tmp_path,
        [
            ["root", "Root", "1", "", "3", "Ana Torres", "CRM"],
            ["child", "Child", "2", "root", "4", "Ana Torres", "CRM"],
            ["leaf", "Leaf", "3", "child", "2", "Ana Torres", "CRM"],
        ],
    )
    ir = parse_draft_markdown(draft, root=tmp_path)
    report = _report(ir, tmp_path)

    assert report.is_valid
    assert report.issues == []


def test_diagram_type_parses_lays_out_and_serialises():
    source = (
        "type: capability-map\n"
        'title: "Capability map: Northwind"\n'
        "heat_scale: importance\n"
        "capabilities:\n"
        "  - {id: customer, name: Customer, level: 1, heat: 3}\n"
        "  - {id: onboarding, name: Onboarding, level: 2, parent: customer, heat: 2}\n"
        "  - {id: identity, name: Identity checks, level: 3, parent: onboarding, heat: 4}\n"
    )
    diagram = parse_diagram(source)
    assert isinstance(diagram, CapabilityDiagram)
    assert check_diagram_source(source) == []

    scene = build_scene(diagram)
    assert len(scene.frames) == 2
    assert len(scene.boxes) == 1
    assert scene.legend is not None
    assert len(scene.legend.items) == 5
    assert scene.legend.items[-1].label == "5 Critical"

    svg = scene_to_svg(scene)
    assert "#1A365D" in svg
    assert "Very high" in svg

    again = parse_diagram(diagram_to_yaml(diagram))
    assert diagram_to_yaml(again) == diagram_to_yaml(diagram)
    assert "Identity checks" in diagram_visible_text(source)


def test_diagram_draws_native_powerpoint_shapes():
    from pptx import Presentation

    from docforge.diagrams.pptx import draw_scene_on_slide

    source = (
        "type: capability-map\n"
        "capabilities:\n"
        "  - {id: root, name: Root, level: 1, heat: 3}\n"
        "  - {id: child, name: Child, level: 2, parent: root, heat: 4}\n"
        "  - {id: leaf, name: Leaf, level: 3, parent: child, heat: 5}\n"
    )
    scene = build_scene(parse_diagram(source))
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, (0, 0, 12192000, 6858000))

    names = [shape.name for shape in slide.shapes]
    assert any(name.startswith("Diagram boundary") for name in names)
    assert any(name.startswith("Diagram legend") for name in names)


def test_diagram_reports_structural_problems():
    source = (
        "type: capability-map\n"
        "capabilities:\n"
        "  - {id: root, name: Root, level: 1, heat: 3}\n"
        "  - {id: child, name: Child, level: 3, parent: root, heat: 9}\n"
        "  - {id: orphan, name: Orphan, level: 2, parent: missing, heat: 3}\n"
    )
    problems = check_diagram_source(source)
    codes = {problem.rule for problem in problems}
    assert "diagram_capability_level" in codes
    assert "diagram_capability_heat" in codes
    assert "diagram_unknown_reference" in codes


def test_example_builds_and_validates():
    example = (
        Path(__file__).resolve().parents[1]
        / "examples"
        / "architecture"
        / "capability-map"
    )
    assert (example / "draft.md").is_file()
    assert (example / "data" / "capabilities.csv").is_file()

    try:
        build = api.build(example, formats=["docx", "pdf"])
        assert build.ok
        report = api.validate(example, generate_previews=False)
        assert report.ok
        assert [problem for problem in report.problems if problem.severity == "error"] == []
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                path.unlink()
        previews = example / "previews"
        if previews.is_dir():
            # validate also writes previews/diagrams/ when a sample build ran before.
            shutil.rmtree(previews)


def test_heat_levels_meet_wcag_contrast():
    from docforge.design import contrast_ratio, current_tokens

    styles = current_tokens().diagram["capability"]
    for level in range(1, 6):
        style = styles[f"heat{level}"]
        ratio = contrast_ratio(style["text"], style["fill"])
        assert ratio >= 4.5, f"heat{level} text on fill is only {ratio:.2f}:1"


def test_heat_tokens_are_a_sequential_blue_scale():
    from docforge.design import relative_luminance, current_tokens

    styles = current_tokens().diagram["capability"]
    luminances = [relative_luminance(styles[f"heat{level}"]["fill"]) for level in range(1, 6)]
    assert luminances == sorted(luminances, reverse=True)


def test_container_titles_and_box_labels_use_the_heat_text_colour():
    from docforge.design import contrast_ratio

    source = (
        "type: capability-map\n"
        "capabilities:\n"
        "  - {id: root, name: Root, level: 1, heat: 5}\n"
        "  - {id: child, name: Child, level: 2, parent: root, heat: 4}\n"
        "  - {id: leaf, name: Leaf, level: 3, parent: child, heat: 5}\n"
    )
    scene = build_scene(parse_diagram(source))
    frames = {frame.id: frame for frame in scene.frames}
    boxes = {box.id: box for box in scene.boxes}

    assert frames["root"].label_color == "#FFFFFF"
    assert frames["root"].label_fill == "#1A365D"
    assert frames["child"].label_color == "#FFFFFF"
    assert frames["child"].label_fill == "#4577B3"
    assert boxes["leaf"].text_color == "#FFFFFF"

    for frame in scene.frames:
        assert contrast_ratio(frame.label_color, frame.label_fill) >= 4.5
    for box in scene.boxes:
        assert contrast_ratio(box.text_color, box.fill) >= 4.5


def test_l3_boxes_keep_equal_padding_inside_their_l2_container():
    source = (
        "type: capability-map\n"
        "capabilities:\n"
        "  - {id: root, name: Root, level: 1, heat: 3}\n"
        "  - {id: one, name: One, level: 2, parent: root, heat: 2}\n"
        "  - {id: a, name: Alpha, level: 3, parent: one, heat: 2}\n"
        "  - {id: b, name: Beta, level: 3, parent: one, heat: 3}\n"
        "  - {id: c, name: Gamma, level: 3, parent: one, heat: 4}\n"
    )
    diagram = parse_diagram(source)
    scene = build_capability_scene(diagram)
    frames = {frame.id: frame for frame in scene.frames}
    parent_of = {item.id: item.parent for item in diagram.capabilities}

    rows: dict[tuple[str, float], list] = {}
    for box in scene.boxes:
        rows.setdefault((parent_of[box.id], box.y), []).append(box)
    for (parent, _), boxes in rows.items():
        frame = frames[parent]
        boxes.sort(key=lambda box: box.x)
        assert boxes[0].x - frame.x == 10.0
        assert frame.x + frame.w - (boxes[-1].x + boxes[-1].w) == 10.0
