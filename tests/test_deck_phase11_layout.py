"""Phase 11 layout requirements: R1 cards, R2 badges, R4 hero slides, R5 timeline."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_AUTO_SIZE
from pptx.util import Inches, Pt
from support import builtin_templates

from docforge.deck import DeckSyntaxError, parse_deck_slides
from docforge.design import current_tokens
from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.pptx_renderer import (
    CARD_BODY_FONT_PT,
    CARD_TITLE_FONT_PT,
    TIMELINE_DETAIL_FONT_PT,
    FontResolver,
    PptxRenderer,
    body_region,
    content_placeholders,
    find_layout,
    measured_lines,
)
from docforge.validate.deck import _font_size, _title_shape

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "decks" / "phase11" / "draft.md"

# Slide order in the phase 11 fixture deck.
TITLE, SECTION1, CARDS3, CARDS6, SECTION2, TIMELINE, COMPARISON, CONTENT, DIAGRAM, CLOSING = range(10)


@pytest.fixture(scope="module")
def deck_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    project = tmp_path_factory.mktemp("phase11-layout")
    templates = project / "templates" / "presentation"
    templates.mkdir(parents=True)
    shutil.copy2(builtin_templates() / "presentation" / "base.pptx", templates / "base.pptx")
    return project


@pytest.fixture(scope="module")
def phase11_deck(deck_project: Path) -> Presentation:
    folder = deck_project / "workspace" / "presentation" / "phase11"
    folder.mkdir(parents=True)
    shutil.copy2(FIXTURE, folder / "draft.md")
    draft = folder / "draft.md"
    out = folder / "draft.pptx"
    result = PptxRenderer().render(
        parse_draft_markdown(draft, root=deck_project), out, deck_project / "templates"
    )
    assert result.success, result.error_message
    return Presentation(str(out))


def shapes_by_name(slide) -> dict[str, object]:
    return {shape.name: shape for shape in slide.shapes}


def region_of(prs: Presentation, layout_name: str) -> tuple[int, int, int, int]:
    layout = find_layout(prs, layout_name)
    boxes = content_placeholders(layout)
    return body_region(prs, boxes[0] if boxes else None)


def accent_rgb() -> RGBColor:
    return RGBColor.from_string(current_tokens().color_value("accent").lstrip("#").upper())


def write_deck(project: Path, slug: str, body: str, *, brand: str | None = None) -> Path:
    folder = project / "workspace" / "presentation" / slug
    folder.mkdir(parents=True, exist_ok=True)
    frontmatter = (
        "---\n"
        "title: 'Order Service Migration'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "date: '2026-11-20'\n"
        "author: 'Deck Team'\n"
        + (f"brand: '{brand}'\n" if brand else "")
        + "---\n\n"
    )
    draft = folder / "draft.md"
    draft.write_text(frontmatter + body, encoding="utf-8")
    return draft


# ---------------------------------------------------------------------------
# R2 Highlight badge is configurable
# ---------------------------------------------------------------------------


def test_highlight_badge_attributes_parse():
    markdown = (
        "<!-- layout: cards -->\n"
        "# Badges\n"
        "## Plain\n- A\n"
        "## Custom {.highlight badge=\"Key decision\"}\n- B\n"
        "## Bare {.highlight badge=\"\"}\n- C\n"
        "## Default {.highlight}\n- D\n"
    )
    cards = parse_deck_slides(markdown)[0].cards
    assert [(card.badge, card.highlight) for card in cards] == [
        (None, False),
        ("Key decision", True),
        ("", True),
        (None, True),
    ]
    assert cards[0].title == "Plain"
    assert cards[1].title == "Custom"
    assert cards[2].title == "Bare"


def test_unknown_attribute_still_fails_and_lists_badge():
    markdown = "<!-- layout: cards -->\n# Bad\n## Card {.highlight colour=\"red\"}\n- A\n"
    with pytest.raises(DeckSyntaxError) as excinfo:
        parse_deck_slides(markdown)
    message = str(excinfo.value)
    assert "unknown attribute" in message
    assert 'badge="..."' in message


def test_badge_on_a_comparison_cell_fails_cleanly():
    markdown = (
        "<!-- layout: comparison -->\n# Table\n"
        "| Criterion | A | B |\n| :--- | :--- | :--- |\n"
        "| Verdict {.highlight badge=\"x\"} | No | Yes |\n"
    )
    with pytest.raises(DeckSyntaxError) as excinfo:
        parse_deck_slides(markdown)
    assert "card headings" in str(excinfo.value)


def test_custom_and_empty_badges_render(phase11_deck: Presentation):
    three = shapes_by_name(phase11_deck.slides[CARDS3])
    assert three["Card 2 badge"].text_frame.text == "Key decision"
    assert "Card 3 badge" not in three
    # The card is still highlighted even without a badge.
    assert three["Card 3"].line.width == three["Card 2"].line.width

    six = shapes_by_name(phase11_deck.slides[CARDS6])
    assert six["Card 1 badge"].text_frame.text == "Recommended"


# ---------------------------------------------------------------------------
# R1 Cards fill the slide
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("slide_index,cards", [(CARDS3, 3), (CARDS6, 6)])
def test_cards_fill_the_body_region(phase11_deck: Presentation, slide_index: int, cards: int):
    prs = phase11_deck
    region = region_of(prs, "cards")
    region_bottom = region[1] + region[3]
    slide = prs.slides[slide_index]
    shapes = shapes_by_name(slide)
    frames = [shapes[f"Card {index}"] for index in range(1, cards + 1)]
    columns = 3 if cards == 6 else cards
    bottom_row = frames[-columns:]
    for frame in bottom_row:
        assert abs((frame.top + frame.height) - region_bottom) <= Inches(0.25)
    # Rows share the height equally (one EMU of rounding is allowed).
    row_heights = [frame.height for frame in frames[::columns]]
    assert max(row_heights) - min(row_heights) <= 1
    if cards == 6:
        first_row_bottom = frames[0].top + frames[0].height
        assert 0 <= frames[3].top - first_row_bottom <= Inches(0.3)


@pytest.mark.parametrize("slide_index", [CARDS3, CARDS6])
def test_card_text_grows_within_the_caps(phase11_deck: Presentation, slide_index: int):
    shapes = shapes_by_name(phase11_deck.slides[slide_index])
    title_run = shapes["Card 1 title"].text_frame.paragraphs[0].runs[0]
    body_run = shapes["Card 1 body"].text_frame.paragraphs[0].runs[0]
    assert title_run.font.size.pt > CARD_TITLE_FONT_PT
    assert title_run.font.size.pt <= 1.4 * current_tokens().type.heading_scale[0] + 0.01
    assert body_run.font.size.pt > CARD_BODY_FONT_PT
    assert body_run.font.size.pt <= 1.5 * current_tokens().type.body_size_pt + 0.01


def test_card_body_stays_top_aligned_under_the_heading(phase11_deck: Presentation):
    shapes = shapes_by_name(phase11_deck.slides[CARDS3])
    heading = shapes["Card 1 title"]
    body = shapes["Card 1 body"]
    assert body.top > heading.top
    assert body.top <= heading.top + heading.height + Inches(0.15)


def text_block_bottom(shape, prs: Presentation):
    """Estimated bottom of a text box from its real font and paragraph spacing."""
    resolver = FontResolver(prs)
    width_pt = shape.width / 12700 - 18.0
    height_pt = 0.0
    for paragraph in shape.text_frame.paragraphs:
        if not paragraph.runs or not paragraph.text.strip():
            continue
        size = paragraph.runs[0].font.size.pt
        lines = measured_lines(paragraph.text, width_pt, size, resolver)
        height_pt += lines * size * 1.32
        if paragraph.space_before is not None:
            height_pt += paragraph.space_before.pt
    return shape.top + Pt(height_pt)


def test_card_text_spreads_across_the_card(phase11_deck: Presentation):
    slide = phase11_deck.slides[CARDS3]
    shapes = shapes_by_name(slide)
    for index in range(1, 4):
        card = shapes[f"Card {index}"]
        body = shapes[f"Card {index} body"]
        bottom = text_block_bottom(body, phase11_deck)
        assert bottom >= card.top + card.height * 0.75
        assert bottom <= card.top + card.height
        assert body.text_frame.paragraphs[1].space_before.pt > 0


# ---------------------------------------------------------------------------
# R4 Title, section and closing slides with presence
# ---------------------------------------------------------------------------


def test_title_slide_has_accent_panel_and_metadata_grid(phase11_deck: Presentation):
    prs = phase11_deck
    slide = prs.slides[TITLE]
    shapes = shapes_by_name(slide)
    panel = shapes["Accent panel"]
    assert panel.width >= prs.slide_width * 0.25
    assert panel.left >= prs.slide_width * 0.55
    assert panel.fill.fore_color.rgb == accent_rgb()

    assert shapes["Hero kicker"].text_frame.text == "Platform review · tracking"
    assert slide.shapes.title.text == "Parcel tracking platform: moving the event pipeline"
    assert shapes["Hero subtitle"].text_frame.text == (
        "How the tracking team moves its workers without losing a scan"
    )
    assert shapes["Hero author"].text_frame.text == "Tracking Platform Team"
    assert shapes["Hero date"].text_frame.text == "29 November 2026"
    assert (
        shapes["Hero kicker"].top
        < slide.shapes.title.top
        < shapes["Hero subtitle"].top
        < shapes["Hero author"].top
        < shapes["Hero date"].top
    )


def test_section_slide_heading_first_with_accent_numeral(phase11_deck: Presentation):
    prs = phase11_deck
    for index, number, heading, subtitle in (
        (SECTION1, "1", "Where we start", "What the pipeline does today and what must not change"),
        (SECTION2, "2", "How we move it", "Build in isolation, prove it under load, then move one worker at a time"),
    ):
        slide = prs.slides[index]
        shapes = shapes_by_name(slide)
        numeral = shapes["Section number"]
        assert numeral.text_frame.text == number
        assert numeral.text_frame.paragraphs[0].runs[0].font.size.pt >= 40
        assert numeral.text_frame.paragraphs[0].runs[0].font.color.rgb == accent_rgb()
        assert slide.shapes.title.text == heading
        assert number not in slide.shapes.title.text
        assert shapes["Section subtitle"].text_frame.text == subtitle
        assert slide.shapes.title.top < shapes["Section subtitle"].top
        assert shapes["Section rule"].fill.fore_color.rgb == accent_rgb()


def test_closing_slide_matches_the_title_grid(phase11_deck: Presentation):
    prs = phase11_deck
    title_shapes = shapes_by_name(prs.slides[TITLE])
    closing_shapes = shapes_by_name(prs.slides[CLOSING])
    assert "Accent panel" in closing_shapes
    assert closing_shapes["Accent panel"].left == title_shapes["Accent panel"].left
    assert closing_shapes["Accent panel"].width == title_shapes["Accent panel"].width
    assert prs.slides[CLOSING].shapes.title.left == prs.slides[TITLE].shapes.title.left
    assert closing_shapes["Hero subtitle"].top > prs.slides[CLOSING].shapes.title.top
    assert "Hero author" in closing_shapes


def test_hero_titles_grow_past_the_content_title_size(phase11_deck: Presentation):
    prs = phase11_deck
    layout = find_layout(prs, "title")
    base_pt = _font_size(_title_shape(layout), layout, 0, True)
    resolver = FontResolver(prs)
    for index in (TITLE, CLOSING):
        title = prs.slides[index].shapes.title
        run = title.text_frame.paragraphs[0].runs[0]
        assert base_pt * 1.25 <= run.font.size.pt <= base_pt * 1.6 + 0.01
        lines = measured_lines(
            title.text_frame.text,
            title.width / 12700,
            run.font.size.pt,
            resolver,
            bold=True,
            is_title=True,
        )
        assert lines <= 3


def test_long_hero_title_stays_above_the_subtitle(deck_project: Path):
    long_title = (
        "Moving the parcel–tracking integration service from the old runtime "
        "to managed containers"
    )
    body = (
        "<!-- layout: title -->\n"
        "Kicker: Migration review\n"
        f"# {long_title}\n"
        "How the move stays reversible\n"
    )
    draft = write_deck(deck_project, "long-hero", body)
    out = draft.parent / "draft.pptx"
    result = PptxRenderer().render(
        parse_draft_markdown(draft, root=deck_project), out, deck_project / "templates"
    )
    assert result.success, result.error_message

    prs = Presentation(str(out))
    title = prs.slides[0].shapes.title
    shapes = shapes_by_name(prs.slides[0])
    subtitle = shapes["Hero subtitle"]
    author = shapes["Hero author"]
    date = shapes["Hero date"]
    assert title.top + title.height <= subtitle.top
    assert subtitle.top + subtitle.height <= author.top
    assert author.top + author.height <= date.top
    assert title.top + title.height <= prs.slide_height
    assert date.top + date.height <= prs.slide_height
    assert title.text_frame.auto_size == MSO_AUTO_SIZE.NONE
    run = title.text_frame.paragraphs[0].runs[0]
    layout = find_layout(prs, "title")
    base_pt = _font_size(_title_shape(layout), layout, 0, True)
    assert base_pt * 1.25 <= run.font.size.pt <= base_pt * 1.6 + 0.01


def test_hero_slides_follow_the_brand_tokens(deck_project: Path):
    brand = {
        "color": {
            "heading": {"light": "#1E3A2F", "print": "#1E3A2F"},
            "accent": {"light": "#0F766E", "print": "#0F766E"},
        }
    }
    brand_path = deck_project / "hero-brand.json"
    brand_path.write_text(json.dumps(brand), encoding="utf-8")
    body = (
        "<!-- layout: title -->\n"
        "Kicker: Review\n"
        "# Branded title\n"
        "Subtitle line\n\n---\n\n"
        "<!-- layout: section -->\n"
        "# 3 · Branded section\n"
        "Under the heading\n"
    )
    draft = write_deck(deck_project, "hero-brand", body, brand="hero-brand.json")
    out = draft.parent / "draft.pptx"
    result = PptxRenderer().render(
        parse_draft_markdown(draft, root=deck_project), out, deck_project / "templates"
    )
    assert result.success, result.error_message

    prs = Presentation(str(out))
    expected = RGBColor.from_string("0F766E")
    assert shapes_by_name(prs.slides[0])["Accent panel"].fill.fore_color.rgb == expected
    numeral = shapes_by_name(prs.slides[1])["Section number"]
    assert numeral.text_frame.paragraphs[0].runs[0].font.color.rgb == expected
    assert numeral.text_frame.text == "3"


# ---------------------------------------------------------------------------
# R5 Timeline phase cards are readable
# ---------------------------------------------------------------------------


def test_timeline_phase_cards_fill_the_region_and_grow(phase11_deck: Presentation):
    prs = phase11_deck
    region = region_of(prs, "timeline")
    region_bottom = region[1] + region[3]
    slide = prs.slides[TIMELINE]
    shapes = shapes_by_name(slide)
    panels = [shapes[f"Timeline detail card {index}"] for index in range(1, 7)]
    assert len({panel.height for panel in panels}) == 1
    gates = [shapes[f"Timeline gate {index}"] for index in range(1, 7) if f"Timeline gate {index}" in shapes]
    assert gates
    assert abs((gates[0].top + gates[0].height) - region_bottom) <= Inches(0.25)

    detail = next(
        shape for shape in slide.shapes
        if shape.has_text_frame and shape.text_frame.text.startswith("inventory\n")
    )
    size = detail.text_frame.paragraphs[0].runs[0].font.size.pt
    assert size >= current_tokens().type.body_size_pt * 0.9
    assert size > TIMELINE_DETAIL_FONT_PT


def test_timeline_details_spread_across_the_phase_card(phase11_deck: Presentation):
    slide = phase11_deck.slides[TIMELINE]
    shapes = shapes_by_name(slide)
    panel = shapes["Timeline detail card 1"]
    detail = next(
        shape for shape in slide.shapes
        if shape.has_text_frame and shape.text_frame.text.startswith("inventory\n")
    )
    assert detail.text_frame.paragraphs[1].space_before.pt > 0
    bottom = text_block_bottom(detail, phase11_deck)
    assert bottom >= panel.top + panel.height * 0.75
    assert bottom <= panel.top + panel.height


def test_timeline_third_field_without_gate_is_phase_details():
    markdown = (
        "<!-- layout: timeline -->\n# Phases\n"
        "- Dev | W4–6 | first move and rollback with the runbook\n"
        "- Build | W5–6 | gate G2: platform, pipelines\n"
    )
    phases = parse_deck_slides(markdown)[0].timeline_phases
    assert phases[0].gate is None
    assert phases[0].details == ["first move and rollback with the runbook"]
    assert phases[1].gate == "gate G2"
    assert phases[1].details == ["platform", "pipelines"]


def test_gateless_fixture_phase_renders_details_and_an_empty_gate_cell(phase11_deck: Presentation):
    slide = phase11_deck.slides[TIMELINE]
    shapes = shapes_by_name(slide)
    detail_text = "first move and rollback with the runbook"
    assert any(
        shape.has_text_frame and detail_text in shape.text_frame.text
        for shape in slide.shapes
    )
    assert "Timeline gate badge 3" not in shapes
    assert "Timeline gate 3" in shapes
    assert shapes["Timeline gate 3"].text_frame.text == ""
