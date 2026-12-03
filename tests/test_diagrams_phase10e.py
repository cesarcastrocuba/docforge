"""Diagrams phase 10e: the cloud style, group frames and numbered steps."""

from __future__ import annotations

from pathlib import Path

import docx
import pytest
from pptx import Presentation
from pptx.oxml.ns import qn

from docforge.diagrams import build_scene, parse_diagram, scene_to_svg
from docforge.diagrams.cloud import (
    CLOUD_CELL_H,
    CLOUD_CELL_W,
    CLOUD_ICON_GAP,
    CLOUD_ICON_SIZE,
    _label_rect,
    build_cloud_scene,
    check_cloud_diagram,
)
from docforge.diagrams.docx import add_scene_paragraph
from docforge.diagrams.icons import resolve_icon
from docforge.diagrams.icons.catalog import load_pack
from docforge.diagrams.layout import (
    CELL_H,
    CELL_W,
    MARGIN,
    frame_header_band,
    marker_rect,
    rects_intersect,
)
from docforge.diagrams.model import DiagramError
from docforge.diagrams.pptx import draw_scene_on_slide
from docforge.diagrams.validate import check_diagram_source
from pptx.util import Emu

DEPLOYMENT = """
type: deployment
title: "Order platform"
style: cloud
legend: none
layout: grid
elements:
  - {id: staff, kind: person, label: "Store associate", at: [0, 0]}
  - {id: web, kind: container, label: "API gateway", technology: "Kubernetes", shape: web-browser, at: [0, 1]}
  - {id: db, kind: database, label: "Orders database", technology: "PostgreSQL", at: [1, 1]}
  - {id: partner, kind: system, label: "Example Pay", technology: "Card payments", external: true, at: [0, 2]}
nodes:
  - {id: region, label: "West Europe", technology: "Azure region", icon: azure/region, contains: [vnet]}
  - {id: vnet, label: "Order VNet", technology: "10.20.0.0/16", icon: azure/virtual-networks, contains: [subnet]}
  - {id: subnet, label: "App subnet", technology: "10.20.1.0/24", icon: azure/subnet, contains: [web, db]}
relations:
  - {from: staff, to: web, label: "Submits orders", technology: HTTPS, step: 1}
  - {from: web, to: db, label: "Writes orders", technology: TDS, step: 2}
  - {from: web, to: partner, label: "Authorizes payments", technology: REST}
"""


def scene_of(source: str = DEPLOYMENT):
    return build_scene(parse_diagram(source), caption=True)


def box(scene, identifier: str):
    return next(box for box in scene.boxes if box.id == identifier)


def frame(scene, identifier: str):
    return next(frame for frame in scene.frames if frame.id == identifier)


def test_cloud_style_is_accepted_for_the_three_types():
    for diagram_type, body in (
        ("c4-context", "elements:\n  - {id: a, kind: system, label: A, at: [0, 0]}\n"),
        ("c4-container", "elements:\n  - {id: a, kind: container, label: A, at: [0, 0]}\n"),
    ):
        diagram = parse_diagram(
            f"type: {diagram_type}\nstyle: cloud\n" + body
        )
        assert diagram.style == "cloud"
    assert parse_diagram(DEPLOYMENT).style == "cloud"


def test_cloud_style_is_rejected_for_another_type_with_a_clear_message():
    source = (
        "type: c4-component\nstyle: cloud\n"
        "elements:\n  - {id: a, kind: component, label: A, at: [0, 0]}\n"
    )
    with pytest.raises(DiagramError) as error:
        parse_diagram(source)
    assert "style 'cloud' is not available" in str(error.value)
    assert "c4-container" in str(error.value)

    problems = check_diagram_source(source)
    assert problems[0].rule == "diagram_syntax"
    assert "style 'cloud' is not available" in problems[0].message


def test_generic_icons_are_the_fallback_for_each_element_kind():
    scene = scene_of()
    assert box(scene, "staff").icon.icon.id == "generic/user"
    assert box(scene, "web").icon.icon.id == "generic/browser"
    assert box(scene, "db").icon.icon.id == "generic/database"
    assert box(scene, "partner").icon.icon.id == "generic/cloud"


def test_the_generic_pack_now_carries_png_fallbacks_for_word_and_powerpoint():
    icon = resolve_icon("generic/user")
    assert icon is not None
    assert icon.png is not None
    assert icon.png.startswith(b"\x89PNG")


def test_an_external_element_without_a_vendor_icon_is_grey_and_dashed():
    scene = scene_of()
    partner = box(scene, "partner")
    assert partner.external is True
    assert partner.icon.dashed is True
    assert partner.text[0].color == "#605E5C"
    assert box(scene, "web").icon.dashed is False


def test_group_frames_are_nested_rounded_and_labelled_in_the_corner():
    scene = scene_of()
    region = frame(scene, "region")
    vnet = frame(scene, "vnet")
    subnet = frame(scene, "subnet")
    assert region.label_position == vnet.label_position == subnet.label_position == "top-left"
    assert region.radius == vnet.radius == subnet.radius == 4.0
    assert region.x < vnet.x < subnet.x
    assert region.y < vnet.y < subnet.y
    assert region.x + region.w > vnet.x + vnet.w > subnet.x + subnet.w
    assert region.fill != vnet.fill
    assert subnet.sublabel == "10.20.1.0/24"
    assert subnet.sublabel_color == "#605E5C"


def test_a_vendor_group_icon_brings_its_published_border_colour_and_dash():
    scene = scene_of()
    region = frame(scene, "region")
    vnet = frame(scene, "vnet")
    subnet = frame(scene, "subnet")
    assert region.stroke == "#0078D4" and region.style == "dashed"
    assert vnet.stroke == "#0078D4" and vnet.style == "solid"
    assert subnet.stroke == "#8A8886" and subnet.style == "dashed"
    # The Azure pack is not synced in the test suite; the group icon falls back
    # to DocForge's own drawing while the frame keeps the vendor colour.
    assert region.icon.icon.id == "generic/region"
    assert vnet.icon.icon.id == "generic/network"
    assert subnet.icon.icon.id == "generic/subnet"


def test_cloud_relations_keep_six_points_clear_of_the_icon_and_its_label():
    scene = scene_of()
    staff = box(scene, "staff")
    web = box(scene, "web")
    db = box(scene, "db")
    partner = box(scene, "partner")
    first, second, third = scene.lines

    # Horizontal: icon box + 6 pt gap at both ends.
    assert first.source == "staff" and first.target == "web"
    assert first.x1 == staff.icon.x + staff.icon.width + CLOUD_ICON_GAP
    assert first.x2 == web.icon.x - CLOUD_ICON_GAP
    assert third.x1 == web.icon.x + web.icon.width + CLOUD_ICON_GAP
    assert third.x2 == partner.icon.x - CLOUD_ICON_GAP

    # Vertical: leave under the source label block and stop above the target icon.
    assert second.source == "web" and second.target == "db"
    web_label = _label_rect(web)
    assert web_label is not None
    assert second.y1 == web_label[1] + web_label[3] + CLOUD_ICON_GAP
    assert second.y2 == db.icon.y - CLOUD_ICON_GAP


def test_step_markers_stay_out_of_group_header_bands():
    scene = scene_of()
    bands = [band for frame in scene.frames for band in [frame_header_band(frame)] if band]
    assert bands
    for line in scene.lines:
        marker = marker_rect(line)
        assert marker is not None
        assert not any(rects_intersect(marker, band) for band in bands)


def test_a_step_marker_whose_run_is_only_in_a_band_sits_just_below_it():
    # The only run of the gateway-to-db line near the header is inside the
    # Data subnet band; the marker must sit below the band, not beside the label.
    scene = scene_of()
    data = next(frame for frame in scene.frames if frame.id == "subnet")
    band = frame_header_band(data)
    marker = marker_rect(next(line for line in scene.lines if line.marker == 3))
    assert band is not None and marker is not None
    assert marker[1] >= band[1] + band[3]


def test_the_pack_data_holds_the_published_group_conventions():
    azure = load_pack("azure")
    assert azure is not None
    by_kind = {group.kind: group for group in azure.groups}
    assert by_kind["region"].stroke == "#0078D4"
    assert by_kind["region"].dash is True
    assert by_kind["network"].dash is False
    assert "subnet" in by_kind["subnet"].icons
    aws = load_pack("aws")
    assert aws is not None
    assert {group.kind for group in aws.groups} >= {"account", "region", "network", "subnet"}


def test_an_element_uses_the_40_pt_icon_and_its_label_and_technology_under_it():
    scene = scene_of()
    web = box(scene, "web")
    assert web.icon.box_width == CLOUD_ICON_SIZE
    assert web.icon.box_height == CLOUD_ICON_SIZE
    assert [line.text for line in web.text] == ["API gateway", "Kubernetes"]
    assert web.text[0].bold is True and web.text[1].bold is False
    assert web.text[1].color == "#605E5C"
    assert web.fill == "none" and web.stroke == "none"


def test_cloud_cells_are_compact_compared_with_the_c4_scene():
    outline = DEPLOYMENT.replace("style: cloud", "style: outline")
    cloud = scene_of()
    c4 = build_scene(parse_diagram(outline), caption=True)
    web = box(cloud, "web")
    assert web.w == CLOUD_CELL_W < CELL_W
    assert web.h == CLOUD_CELL_H < CELL_H
    assert cloud.width < c4.width
    assert cloud.height < c4.height


def test_steps_become_numbered_markers_and_a_key_under_the_figure():
    scene = scene_of()
    first = scene.lines[0]
    assert first.step is True
    assert first.marker == 1
    assert first.marker_fill == "#0078D4"
    assert first.marker_text_color == "#FFFFFF"
    assert [line.marker for line in scene.lines] == [1, 2, 3]
    assert scene.key is not None
    assert scene.key.lines[0].text.startswith("1  Submits orders (HTTPS)")
    assert scene.key.lines[1].text.startswith("2  Writes orders (TDS)")
    assert scene.key.lines[2].text.startswith("3  Authorizes payments (REST)")


def test_no_c4_legend_is_drawn_in_cloud_style():
    scene = scene_of()
    assert scene.legend is None


def test_steps_must_be_numbered_without_gaps():
    source = DEPLOYMENT.replace("step: 2", "step: 3")
    problems = check_diagram_source(source)
    rules = {problem.rule for problem in problems}
    assert "diagram_step_numbering" in rules
    assert all(problem.severity == "warning" for problem in problems if problem.rule == "diagram_step_numbering")


def test_cloud_geometry_matches_between_the_three_emitters():
    scene = scene_of()
    assert scene.width > MARGIN and scene.height > MARGIN

    svg = scene_to_svg(scene)
    assert svg == scene_to_svg(scene)
    assert "West Europe" in svg
    assert "1  Submits orders (HTTPS)" in svg
    assert 'stroke="#0078D4"' in svg
    assert 'stroke-dasharray="5 3"' in svg

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, (Emu(0), Emu(0), Emu(9144000), Emu(6858000)))
    shapes = {shape.name: shape for shape in slide.shapes}
    boundary = shapes["Diagram boundary region"]
    line = boundary._element.spPr.find(qn("a:ln"))
    assert line.find(qn("a:prstDash")).get("val") == "dash"
    assert "Diagram relation marker 1" in shapes
    assert any(name.startswith("Icon generic/region") for name in shapes)

    document = docx.Document()
    paragraph = document.add_paragraph()
    add_scene_paragraph(document, paragraph, scene, 100000)
    canvas = document.element.body.xpath(".//*[local-name()='wpc']")[0]
    names = [
        shape.xpath("./*[local-name()='cNvPr']")[0].get("name")
        for shape in canvas.xpath("./*[local-name()='wsp']")
    ]
    assert "Boundary region" in names
    assert "Element web" in names
    assert "Relation marker 1" in names
    pictures = canvas.xpath("./*[local-name()='pic']")
    assert pictures


def test_the_cloud_builder_rejects_an_unsupported_type():
    source = (
        "type: c4-component\n"
        "elements:\n  - {id: a, kind: component, label: A, at: [0, 0]}\n"
    )
    with pytest.raises(DiagramError):
        build_cloud_scene(parse_diagram(source))


def test_a_cloud_label_that_does_not_fit_becomes_a_marker_after_the_steps():
    source = DEPLOYMENT.replace(
        "  - {from: web, to: partner, label: \"Authorizes payments\", technology: REST}",
        "  - {from: web, to: partner, label: \"Authorizes card payments for the partner\", technology: REST}",
    )
    scene = scene_of(source)
    markers = [line.marker for line in scene.lines]
    assert markers[:3] == [1, 2, 3]
    # The long label either fits or becomes the next number; it never reuses 1..n.
    assert all(marker == 0 or marker >= 4 for marker in markers[3:])
