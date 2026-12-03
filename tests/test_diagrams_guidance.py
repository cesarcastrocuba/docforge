"""Vendor diagram guidance: metadata, icon and arrow notices, and WCAG AA contrast.

Sources: the Azure Well-Architected diagram guidance and the Azure icon terms.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docforge.diagrams.contrast import ratio, with_contrast
from docforge.diagrams.layout import box_text_color, build_scene, frame_label_color
from docforge.diagrams.model import DiagramError, diagram_caption, parse_diagram
from docforge.diagrams.validate import check_diagram_source

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"

CONTAINER = """type: c4-container
title: Orders
elements:
  - {id: api, kind: container, label: Order API, technology: Go, description: Takes orders}
  - {id: db, kind: database, label: Orders DB, technology: PostgreSQL, description: Keeps orders}
  - {id: bank, kind: system, external: true, label: Bank, description: Settles payments}
relations:
  - {from: api, to: db, label: Stores orders, technology: SQL}
  - {from: api, to: bank, label: Settles payments, technology: HTTPS}
"""


def _rules(source: str) -> dict:
    found = {}
    for problem in check_diagram_source(source):
        found.setdefault(problem.rule, []).append(problem)
    return found


# Metadata.


def test_metadata_is_printed_after_the_caption():
    source = CONTAINER.replace(
        "title: Orders\n", "title: Orders\nversion: 1.2\nupdated: 2026-12-02\nauthor: Platform team\n"
    )
    caption = diagram_caption(parse_diagram(source))

    assert caption == "Container diagram: Orders · v1.2 · updated 2026-12-02 · Platform team"
    assert build_scene(parse_diagram(source)).caption == caption


def test_a_diagram_without_metadata_keeps_its_caption():
    assert diagram_caption(parse_diagram(CONTAINER)) == "Container diagram: Orders"


def test_updated_must_be_a_date():
    with pytest.raises(DiagramError, match="updated"):
        parse_diagram(CONTAINER.replace("title: Orders\n", "title: Orders\nupdated: last week\n"))


# Icon notices.


def test_a_product_icon_without_the_product_name_is_noted():
    source = CONTAINER.replace("description: Takes orders}", "description: Takes orders, icon: azure/aks}")
    unnamed = _rules(source)["diagram_icon_product_unnamed"]

    assert unnamed[0].severity == "info" and unnamed[0].ids == ("api",)


@pytest.mark.parametrize("technology", ["Azure Kubernetes Service", "AKS", "Kubernetes"])
def test_naming_the_product_anywhere_near_the_icon_is_enough(technology):
    source = CONTAINER.replace(
        "technology: Go, description: Takes orders}",
        f"technology: {technology}, description: Takes orders, icon: azure/aks}}",
    )
    assert "diagram_icon_product_unnamed" not in _rules(source)


def test_a_context_diagram_with_a_product_icon_is_noted():
    source = """type: c4-context
title: Orders
elements:
  - {id: shop, kind: system, label: Shop, description: Sells things, icon: azure/aks}
  - {id: bank, kind: system, external: true, label: Bank, description: Settles payments}
relations:
  - {from: shop, to: bank, label: Settles payments}
"""
    rules = _rules(source)

    assert rules["diagram_context_vendor_icon"][0].severity == "info"
    assert "diagram_icon_product_unnamed" not in rules


def test_generic_icons_raise_nothing():
    source = CONTAINER.replace("description: Takes orders}", "description: Takes orders, icon: generic/server}")
    rules = _rules(source)
    assert "diagram_icon_product_unnamed" not in rules


# Two-headed arrows.


def test_a_two_headed_caller_arrow_is_noted():
    source = CONTAINER.replace("technology: SQL}", "technology: SQL, bidirectional: true}")
    noted = _rules(source)["diagram_bidirectional_arrow"]

    assert noted[0].severity == "info" and noted[0].ids == ("api", "db")


@pytest.mark.parametrize("label", ["Replicates to", "Syncs with", "Mirrors", "Peers with"])
def test_a_symmetric_two_headed_arrow_is_fine(label):
    source = CONTAINER.replace(
        "{from: api, to: db, label: Stores orders, technology: SQL}",
        f"{{from: api, to: db, label: {label}, technology: SQL, bidirectional: true}}",
    )
    assert "diagram_bidirectional_arrow" not in _rules(source)


DEPLOYMENT = """type: deployment
title: Bakery orders
layout: grid
nodes:
  - {id: cloud, label: Bakery cloud, contains: [web, data]}
elements:
  - {id: web, kind: container, label: Shop, technology: Web tier, icon: azure/app-services, at: [0, 0]}
  - {id: data, kind: database, label: Orders, technology: Relational, icon: azure/azure-sql, at: [1, 0]}
relations:
  - {from: web, to: data, label: Reads and writes, technology: TDS 1433, bidirectional: true}
"""


@pytest.mark.parametrize("style", ["classic", "outline", "cloud"])
@pytest.mark.parametrize("kind", ["container", "deployment"])
def test_every_style_raises_the_guidance_notices(style, kind):
    """The cloud style, which draws vendor icons, gets the notices too."""
    base = (
        CONTAINER.replace("description: Takes orders}", "description: Takes orders, icon: azure/aks}").replace(
            "technology: SQL}", "technology: SQL, bidirectional: true}"
        )
        if kind == "container"
        else DEPLOYMENT
    )
    rules = _rules(base.replace("\ntitle:", f"\nstyle: {style}\ntitle:", 1))

    assert rules["diagram_icon_product_unnamed"]
    assert rules["diagram_bidirectional_arrow"]


# Contrast.


def _pairs(scene):
    for box in scene.boxes:
        if box.label_below or not box.fill or not box.fill.startswith("#"):
            continue
        for line in box.text:
            yield line.color or box_text_color(box), box.fill, line
    for frame in scene.frames:
        if frame.label and frame.label_position != "none" and frame.fill and frame.fill.startswith("#"):
            yield frame_label_color(frame), frame.label_fill or frame.fill, None


def test_the_classic_palette_is_under_aa_without_the_field():
    scene = build_scene(parse_diagram(CONTAINER))
    assert min(ratio(fg, bg) for fg, bg, _ in _pairs(scene)) < 4.5


@pytest.mark.parametrize("style", ["classic", "outline", "cloud"])
@pytest.mark.parametrize(
    "name", ["container.yaml", "context.yaml", "nested-boundaries.yaml", "phase15/r6-aligned-frames.yaml"]
)
def test_contrast_aa_lifts_every_text_pair(style, name):
    path = FIXTURES / name
    if not path.is_file():
        pytest.skip(f"no fixture {name}")
    source = path.read_text(encoding="utf-8").replace("\ntitle:", "\ncontrast: aa\ntitle:", 1)
    diagram = parse_diagram(source)
    if style == "cloud" and diagram.type == "c4-component":
        pytest.skip("the cloud style has no component diagram")
    scene = build_scene(diagram, style=style)

    for fg, bg, line in _pairs(scene):
        need = 3.0 if line is not None and (line.size >= 18 or (line.bold and line.size >= 14)) else 4.5
        assert ratio(fg, bg) >= need - 1e-6, (fg, bg)


def test_contrast_keeps_the_hue_and_the_legend_matches():
    scene = build_scene(parse_diagram(CONTAINER.replace("title: Orders", "contrast: aa\ntitle: Orders")))
    api = next(box for box in scene.boxes if box.id == "api")

    assert api.fill != "#438DD5" and api.fill.startswith("#")
    red, green, blue = (int(api.fill[i : i + 2], 16) for i in (1, 3, 5))
    assert blue > green > red  # still blue
    if scene.legend is not None:
        swatches = {item.swatch.fill for item in scene.legend.items if item.swatch is not None}
        assert "#438DD5" not in swatches


def test_without_the_field_the_scene_is_untouched():
    scene = build_scene(parse_diagram(CONTAINER))
    assert with_contrast(scene, parse_diagram(CONTAINER)) is scene


# AWS conventions: addresses, text size, alt text, open arrows.


@pytest.mark.parametrize(
    "technology, flagged",
    [
        ("10.0.0.0/16", False),
        ("192.168.1.0/24", False),
        ("203.0.113.10", False),
        ("2001:db8::/32", False),
        ("8.8.8.8", True),
        ("52.20.1.0/24", True),
        ("2600:1f18::/32", True),
        ("HTTPS 443", False),
    ],
)
def test_a_public_address_is_flagged(technology, flagged):
    source = CONTAINER.replace("technology: SQL}", f"technology: '{technology}'}}")
    rules = _rules(source)

    assert ("diagram_public_address" in rules) is flagged
    if flagged:
        assert rules["diagram_public_address"][0].severity == "warning"


def test_small_text_on_a_slide_is_noted_and_min_text_silences_it():
    from docforge.diagrams.validate import check_diagram_source as check

    source = (FIXTURES / "phase16" / "r3-min-text.yaml").read_text(encoding="utf-8")
    tight = (300.0, 140.0)
    without = source.replace("min_text: 7\n", "")

    assert "diagram_text_small" in {p.rule for p in check(without, region=tight)}
    assert "diagram_text_small" not in {p.rule for p in check(source, region=tight)}
    assert "diagram_text_small" not in {p.rule for p in check(without)}  # no slide, no notice


def test_alt_replaces_the_generated_description():
    from docforge.diagrams.svg import scene_description, scene_to_svg

    alt = "The order API stores orders and settles payments with the bank."
    with_alt = build_scene(parse_diagram(CONTAINER.replace("title: Orders", f"alt: {alt}\ntitle: Orders")))
    without = build_scene(parse_diagram(CONTAINER))

    assert scene_description(with_alt) == alt
    assert f"<desc>{alt}</desc>" in scene_to_svg(with_alt)
    assert scene_description(without).startswith("Elements: ")


def test_open_arrows_change_every_plain_line_and_the_legend():
    scene = build_scene(parse_diagram(CONTAINER.replace("title: Orders", "arrows: open\ntitle: Orders")))

    assert {line.arrow for line in scene.lines} == {"open"}
    if scene.legend is not None:
        assert all(item.line.arrow == "open" for item in scene.legend.items if item.line is not None)


def test_default_arrows_stay_filled():
    assert {line.arrow for line in build_scene(parse_diagram(CONTAINER)).lines} == {"filled"}
