"""Diagrams phase 16b: text economy (R3 minimum text, R4 key: auto, R5 pills)."""

from __future__ import annotations

from pathlib import Path

import docx
import pytest
from lxml import etree
from pptx import Presentation
from pptx.util import Emu

from docforge.diagrams.docx import add_scene_paragraph
from docforge.diagrams.economy import common_technology, port_of, protocol_of
from docforge.diagrams.layout import build_scene, scene_slide_font_size
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.pptx import draw_scene_on_slide
from docforge.diagrams.svg import scene_to_svg
from docforge.diagrams.validate import check_diagram_source

PHASE15 = Path(__file__).parent / "fixtures" / "diagrams" / "phase15"
PHASE16 = Path(__file__).parent / "fixtures" / "diagrams" / "phase16"
REGION = (864.0, 356.4)


def _source(name: str) -> str:
    return (PHASE16 / name).read_text(encoding="utf-8")


def _rules(source: str, region=REGION) -> dict:
    return {
        problem.rule: problem
        for problem in check_diagram_source(source, region=region)
    }


def _printed(source: str) -> float:
    return scene_slide_font_size(build_scene(parse_diagram(source), region=REGION), REGION)


# R5: pill text.


@pytest.mark.parametrize(
    "technology, port, protocol",
    [
        ("HTTPS 443", "443", "HTTPS"),
        ("Kafka 9092", "9092", "Kafka"),
        ("gRPC", None, "gRPC"),
        ("TCP/1433", "1433", "TCP"),
        ("443", None, "443"),
    ],
)
def test_the_port_is_the_last_numeric_token(technology, port, protocol):
    assert port_of(technology) == port
    assert protocol_of(technology) == protocol


def test_pill_port_on_one_relation_shows_only_its_port():
    source = _source("r5-pills-auto.yaml").replace("pills: auto\n", "").replace(
        "technology: Kafka 9092}", "technology: Kafka 9092, pill: port}"
    )
    texts = [pill.text.text for pill in build_scene(parse_diagram(source)).pills]

    assert "9092" in texts
    assert texts.count("HTTPS 443") == 6


def test_pills_auto_moves_the_common_technology_to_the_key():
    scene = build_scene(parse_diagram(_source("r5-pills-auto.yaml")))

    assert sorted(pill.text.text for pill in scene.pills) == ["Kafka 9092", "SSH 22"]
    assert [line.text for line in scene.key.lines] == ["Unlabelled lines: HTTPS 443"]


def test_pills_auto_hides_nothing_under_the_share():
    # Four of eight lines (50 %) share HTTPS 443: under the 60 % share.
    source = _source("r5-pills-auto.yaml")
    for relation in ("Fixes loans", "Checks stock"):
        source = source.replace(
            f"label: {relation}, technology: HTTPS 443", f"label: {relation}, technology: HTTP 80"
        )
    scene = build_scene(parse_diagram(source))

    assert len(scene.pills) == 8
    assert scene.key is None


def test_pills_auto_keeps_a_custom_pill_text():
    source = _source("r5-pills-auto.yaml").replace(
        "label: Borrows, technology: HTTPS 443}",
        'label: Borrows, technology: HTTPS 443, pill: "Wi-Fi 443"}',
    )
    texts = [pill.text.text for pill in build_scene(parse_diagram(source)).pills]

    assert "Wi-Fi 443" in texts
    assert common_technology(parse_diagram(source).relations) == "HTTPS 443"


def test_port_key_lists_each_port_once_in_order_of_first_use():
    scene = build_scene(parse_diagram(_source("r5-port-key.yaml")))

    assert sorted({pill.text.text for pill in scene.pills}) == ["22", "443", "9092"]
    assert [line.text for line in scene.key.lines] == ["Ports: 443 HTTPS · 9092 Kafka · 22 SSH"]


def test_the_key_lines_reach_pptx_and_docx():
    scene = build_scene(parse_diagram(_source("r5-pills-auto.yaml")), region=REGION)
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(
        slide, scene, (Emu(457200), Emu(914400), Emu(int(864 * 12700)), Emu(int(356.4 * 12700)))
    )
    slide_xml = etree.tostring(slide.shapes._spTree).decode("utf-8")
    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 451.0, 600.0)
    body = etree.tostring(document.element.body).decode("utf-8")

    for text in ("Unlabelled lines: HTTPS 443", "Kafka 9092", "SSH 22"):
        assert text in slide_xml
        assert text in body
        assert text in scene_to_svg(scene)


def test_the_rewritten_pills_are_checked_not_the_written_ones():
    rules = _rules(_source("r5-pills-auto.yaml"))

    assert "diagram_label_overlap" not in rules


# R4: key: auto.


def test_key_auto_keeps_the_position_that_prints_largest():
    source = _source("r5-pills-auto.yaml").replace("pills: auto\n", "pills: auto\nkey: auto\n")
    chosen = _printed(source)
    for position in ("bottom", "top-left", "right"):
        assert chosen >= _printed(source.replace("key: auto", f"key: {position}")) - 1e-9


def test_key_auto_without_a_region_is_the_bottom_key():
    source = _source("r5-pills-auto.yaml")
    auto = source.replace("pills: auto\n", "pills: auto\nkey: auto\n")

    assert scene_to_svg(build_scene(parse_diagram(auto))) == scene_to_svg(
        build_scene(parse_diagram(source))
    )
    assert "diagram_auto_adjusted" not in _rules(auto, region=None)


def test_key_auto_breaks_ties_to_the_top_left():
    # No key at all: every position prints the same, so the tie goes top-left.
    source = (PHASE15 / "r7-one-axis.yaml").read_text(encoding="utf-8")
    auto = source.replace("layout: grid\n", "layout: grid\nkey: auto\n")

    assert scene_to_svg(build_scene(parse_diagram(auto), region=REGION)) == scene_to_svg(
        build_scene(
            parse_diagram(source.replace("layout: grid\n", "layout: grid\nkey: top-left\n")),
            region=REGION,
        )
    )


# R3: min_text.


def test_min_text_reaches_the_target_and_reports_its_steps():
    source = _source("r3-min-text.yaml")
    without = _printed(source.replace("min_text: 7\n", ""))
    reached = _printed(source)
    rules = _rules(source)

    assert without < 7.0 <= reached
    assert "diagram_text_below_minimum" not in rules
    message = rules["diagram_auto_adjusted"].message
    assert rules["diagram_auto_adjusted"].severity == "info"
    assert message.index("spacing: compact") < message.index("pills: port")


def test_min_text_out_of_reach_warns_with_the_reached_size():
    source = _source("r3-min-text.yaml").replace("min_text: 7", "min_text: 9")
    rules = _rules(source)

    warning = rules["diagram_text_below_minimum"]
    assert warning.severity == "warning"
    assert "under min_text 9 pt" in warning.message
    assert "pills: auto" in rules["diagram_auto_adjusted"].message


@pytest.mark.parametrize(
    "explicit, forbidden",
    [
        ("spacing: normal\n", "spacing: compact"),
        ("key: bottom\n", "key: auto"),
        ("pills: full\n", "pills: port"),
    ],
)
def test_min_text_never_overrides_an_explicit_choice(explicit, forbidden):
    source = _source("r3-min-text.yaml").replace(
        "min_text: 7\n", f"min_text: 9\n{explicit}"
    )
    message = _rules(source)["diagram_auto_adjusted"].message

    assert forbidden not in message


def test_min_text_already_met_takes_no_step():
    source = _source("r3-min-text.yaml").replace("min_text: 7", "min_text: 5")

    assert "diagram_auto_adjusted" not in _rules(source)
    assert _printed(source) == _printed(source.replace("min_text: 5\n", ""))


def test_min_text_without_a_region_changes_nothing():
    source = _source("r3-min-text.yaml")

    assert scene_to_svg(build_scene(parse_diagram(source))) == scene_to_svg(
        build_scene(parse_diagram(source.replace("min_text: 7\n", "")))
    )


def test_the_new_fields_round_trip_through_yaml():
    from docforge.diagrams.model import diagram_to_yaml

    diagram = parse_diagram(_source("r5-port-key.yaml").replace("port_key: true", "port_key: true\nmin_text: 6.5\nkey: auto"))
    text = diagram_to_yaml(diagram)

    assert "pills: port" in text and "port_key: true" in text
    assert "min_text: 6.5" in text and "key: auto" in text
    assert parse_diagram(text).pills == "port"
