"""Phase 12c unit 1 tests: column stacks (R8), card rows and footer (R9), trailing text (R12)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.util import Emu, Pt
from typer.testing import CliRunner
import pypdf

from docforge import api
from docforge.cli import app
from docforge.deck import (
    CondensedSheet,
    DeckSyntaxError,
    group_condensed_sheets,
    parse_deck_slides,
    plain_text,
    prepare_variant_slides,
)
from docforge.diagrams import build_scene, find_diagram_blocks, parse_diagram
from docforge.profiles import profile_for
from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.deck_condensed import MIN_BODY_PT, plan_sheet
from docforge.renderers.pptx_renderer import (
    FontResolver,
    _condensed_diagram_required,
    _CONDENSED_MIN_DIAGRAM,
    condensed_panel_measure,
    condensed_panel_regions,
    condensed_sheet_geometry,
    content_lead_error,
    content_subregions,
    deck_diagram_regions,
    diagram_draw_region,
    exact_width_pt,
    measured_width_pt,
    open_base_presentation,
    region_size_pt,
    split_content_lead,
    _condensed_table_layout,
)
from docforge.sources import deck_markdown
from support import builtin_templates

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "decks" / "phase12c" / "layout" / "draft.md"
runner = CliRunner()

BODY_REGION = (0, 0, int(864 * 12700), int(356.4 * 12700))


def write_deck(
    project: Path,
    slug: str,
    body: str,
    *,
    variants: str = "[full]",
) -> Path:
    folder = project / "workspace" / "presentation" / slug
    folder.mkdir(parents=True, exist_ok=True)
    frontmatter = (
        "---\n"
        "title: 'Parcel Tracking'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "date: '2026-11-29'\n"
        f"variants: {variants}\n"
        "---\n\n"
    )
    draft = folder / "draft.md"
    draft.write_text(frontmatter + body, encoding="utf-8")
    return draft


def shape_named(slide, name: str):
    return next(shape for shape in slide.shapes if shape.name == name)


def plan(markdown: str, region=BODY_REGION):
    slides = parse_deck_slides(markdown)
    sheet = group_condensed_sheets(prepare_variant_slides(slides, "condensed"))[0]
    assert isinstance(sheet, CondensedSheet)
    return sheet, plan_sheet(
        sheet,
        region,
        lambda member, width, body_pt: condensed_panel_measure(
            member, width, body_pt, False, None
        ),
    )


@pytest.fixture(scope="module")
def deck_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    project = tmp_path_factory.mktemp("phase12c-layout")
    templates = project / "templates" / "presentation"
    templates.mkdir(parents=True)
    shutil.copy2(builtin_templates() / "presentation" / "base.pptx", templates / "base.pptx")
    return project


@pytest.fixture(scope="module")
def built_fixture(deck_project: Path) -> Path:
    folder = deck_project / "workspace" / "presentation" / "phase12c"
    folder.mkdir(parents=True)
    shutil.copy2(FIXTURE, folder / "draft.md")
    result = runner.invoke(app, ["build", str(folder)])
    assert result.exit_code == 0, result.output
    return folder


def panel_shapes(slide):
    return [
        shape
        for shape in slide.shapes
        if shape.name.startswith("Panel ") and shape.name.split()[-1].isdigit()
    ]


def panel_for_heading(slide, heading: str):
    index = next(
        shape.name.split()[1]
        for shape in slide.shapes
        if shape.name.startswith("Panel ") and shape.has_text_frame
        and shape.text_frame.text == heading and shape.name.endswith("heading")
    )
    return shape_named(slide, f"Panel {index}")


# ---------------------------------------------------------------------------
# R8: stacking panels with `below`
# ---------------------------------------------------------------------------


def test_below_stacks_the_cards_under_the_table_beside_the_diagram():
    sheet, layout = plan(
        "<!-- layout: section -->\n# 1 · Part\nSub\n"
        "---\n"
        "<!-- layout: comparison -->\n# Options\n"
        "| A | B |\n| :--- | :--- |\n| x | y |\n"
        "---\n"
        "<!-- layout: cards -->\n# Archetypes\n<!-- condensed: below -->\n"
        "## One\n- a\n## Two\n- b\n"
        "---\n"
        "<!-- layout: content -->\n# Deployment\n<!-- condensed: beside width=45% -->\n"
        "```diagram\n"
        "type: c4-context\n"
        "elements:\n"
        "  - {id: a, kind: system, label: Alpha}\n"
        "```\n"
    )
    assert [member.title for member in sheet.members] == ["Options", "Archetypes", "Deployment"]
    assert layout.rows == 1
    table, cards, diagram = layout.panels
    assert table.left == cards.left
    assert table.width == cards.width
    assert table.top + table.height <= cards.top
    assert diagram.left >= table.left + table.width
    assert diagram.top == table.top
    # The single diagram spans the whole row, which the stack fills.
    assert diagram.height == cards.top + cards.height - diagram.top
    assert not layout.overflow


def test_stacked_panels_share_their_column_height_in_proportion():
    sheet, layout = plan(
        "<!-- layout: section -->\n# 1 · Part\nSub\n"
        "---\n"
        "<!-- layout: content -->\n# Short\nOne line.\n"
        "---\n"
        "<!-- layout: content -->\n# Long\n"
        + "\n".join("A much longer paragraph that wraps several times in its column." for _ in range(4))
        + "\n<!-- condensed: below -->\n"
        "---\n"
        "<!-- layout: content -->\n# Side\n<!-- condensed: beside width=50% -->\n"
        "Beside text.\n"
    )
    assert layout.rows == 1
    short, long, side = layout.panels
    assert short.left == long.left
    assert short.top + short.height <= long.top
    assert long.top + long.height <= side.top + side.height
    assert long.required > short.required
    assert long.height > short.height
    # The side panel is a column of its own, so it spans the row.
    assert side.left >= short.left + short.width
    assert side.top == short.top
    assert side.height == long.top + long.height - side.top


def test_below_on_the_first_panel_needs_a_panel_above_it():
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: section -->\n# 1 · Part\nSub\n"
            "---\n"
            "<!-- layout: content -->\n# First\n<!-- condensed: below -->\nText\n"
        )
    assert "needs a panel above it" in str(caught.value)
    assert caught.value.rule == "deck_condensed_below"


def test_a_section_body_counts_as_the_panel_above_a_below_panel():
    slides = parse_deck_slides(
        "<!-- layout: section -->\n# 1 · Part\nSub\n- A section sentence.\n"
        "---\n"
        "<!-- layout: content -->\n# First member\n<!-- condensed: below -->\nText\n"
    )
    sheet = group_condensed_sheets(prepare_variant_slides(slides, "condensed"))[0]
    assert [member.title for member in sheet.members] == ["", "First member"]


@pytest.mark.parametrize(
    ("directive", "snippet"),
    [
        ("<!-- condensed: below beside -->", "cannot be combined with 'condensed: beside'"),
        ("<!-- condensed: below width=40% -->", "cannot be combined with 'width=NN%'"),
    ],
)
def test_below_with_beside_or_width_is_a_syntax_error(directive: str, snippet: str):
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: content -->\n# First\nText\n"
            "---\n"
            f"<!-- layout: content -->\n# Second\n{directive}\nText\n"
        )
    assert snippet in str(caught.value)


def test_row_widths_count_columns_not_stacked_panels():
    # 60 % + 30 % leaves room: the stacked panel has no width of its own.
    sheet, layout = plan(
        "<!-- layout: section -->\n# 1 · Part\nSub\n"
        "---\n"
        "<!-- layout: content -->\n# Wide\n<!-- condensed: beside width=60% -->\nWide text.\n"
        "---\n"
        "<!-- layout: content -->\n# Stacked\n<!-- condensed: below -->\nStacked text.\n"
        "---\n"
        "<!-- layout: content -->\n# Narrow\n<!-- condensed: beside width=30% -->\nNarrow.\n"
    )
    assert layout.rows == 1
    wide, stacked, narrow = layout.panels
    assert wide.left == stacked.left
    assert stacked.top >= wide.top + wide.height
    assert narrow.left > wide.left + wide.width
    assert wide.width < narrow.left - wide.left + 1


# ---------------------------------------------------------------------------
# R9: cards on one row, and the footer line
# ---------------------------------------------------------------------------


def test_cards_columns_parses_and_rejects_bad_values():
    slide = parse_deck_slides(
        "<!-- layout: cards -->\n# Five\n<!-- cards: columns=5 -->\n"
        "## A\n- a\n## B\n- b\n"
    )[0]
    assert slide.cards_columns == 5

    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: cards -->\n# Five\n<!-- cards: columns=7 -->\n## A\n- a\n## B\n- b\n"
        )
    assert "1 to 6" in str(caught.value)

    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides("<!-- layout: content -->\n# Text\n<!-- cards: columns=3 -->\nText\n")
    assert "only valid on a 'cards' slide" in str(caught.value)


def test_five_cards_share_one_row_with_columns_five(deck_project: Path):
    body = (
        "<!-- layout: cards -->\n# Five shapes\n<!-- cards: columns=5 -->\n"
        + "\n".join(f"## Shape {index}\n- one\n- two" for index in range(1, 6))
        + "\n"
    )
    draft = write_deck(deck_project, "columns-five", body)
    result = runner.invoke(app, ["build", str(draft.parent)])
    assert result.exit_code == 0, result.output
    prs = Presentation(str(draft.parent / "draft.pptx"))
    cards = [shape_named(prs.slides[0], f"Card {index}") for index in range(1, 6)]
    assert {card.top for card in cards} == {cards[0].top}
    assert [card.left for card in cards] == sorted(card.left for card in cards)
    assert len({card.width for card in cards}) == 1


def test_cards_footer_is_drawn_under_the_grid_and_keeps_the_label_bold(deck_project: Path):
    body = (
        "<!-- layout: cards -->\n# Three cards\n"
        "## One\n- a\n## Two\n- b\n## Three\n- c\n\n"
        "**Frameworks:** every card shares the same contract.\n"
    )
    draft = write_deck(deck_project, "cards-footer", body)
    result = runner.invoke(app, ["build", str(draft.parent)])
    assert result.exit_code == 0, result.output
    slide = Presentation(str(draft.parent / "draft.pptx")).slides[0]
    footer = shape_named(slide, "Cards footer")
    assert footer.text_frame.text.startswith("Frameworks: every card")
    bold = [
        run.font.bold
        for paragraph in footer.text_frame.paragraphs
        for run in paragraph.runs
        if run.text.startswith("Frameworks:")
    ]
    assert bold == [True]
    lowest_card = max(
        shape_named(slide, f"Card {index}").top + shape_named(slide, f"Card {index}").height
        for index in range(1, 4)
    )
    assert footer.top >= lowest_card


def test_cards_footer_is_drawn_on_the_condensed_sheet(built_fixture: Path):
    prs = Presentation(str(built_fixture / "draft.condensed.pptx"))
    sheet = next(
        slide
        for slide in prs.slides
        if any(
            shape.name == "Panel 2 heading" and shape.text_frame.text == "1 · Archetypes"
            for shape in slide.shapes
            if shape.has_text_frame
        )
    )
    footer = shape_named(sheet, "Cards footer")
    assert "Frameworks:" in footer.text_frame.text
    panel = panel_for_heading(sheet, "1 · Archetypes")
    assert footer.top >= panel.top
    assert footer.top + footer.height <= panel.top + panel.height


def test_a_paragraph_before_the_last_bullets_is_not_a_footer():
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: cards -->\n# Two\n## A\nPlain text inside the card\n- a\n"
        )
    assert "unexpected text in 'cards'" in str(caught.value)


# ---------------------------------------------------------------------------
# R12: text after the figure
# ---------------------------------------------------------------------------


def test_content_subregions_reserve_a_trailing_region():
    slide = parse_deck_slides(
        "<!-- layout: content -->\n# Chart\n"
        "Lead sentence before.\n\n"
        "```diagram\n"
        "type: c4-context\n"
        "elements:\n"
        "  - {id: a, kind: system, label: Alpha}\n"
        "```\n\n"
        "- Rule under the figure\n- Second rule\n"
    )[0]
    lead, trailing = split_content_lead(slide)
    assert [item.text for item in lead] == ["Lead sentence before."]
    assert [item.text for item in trailing] == ["Rule under the figure", "Second rule"]
    regions = content_subregions(slide, BODY_REGION)
    assert regions.lead is not None and regions.trailing is not None
    assert regions.lead[1] + regions.lead[3] <= regions.primary[1]
    assert regions.primary[1] + regions.primary[3] <= regions.trailing[1]
    assert regions.trailing[1] + regions.trailing[3] == BODY_REGION[1] + BODY_REGION[3]
    assert content_lead_error(slide, BODY_REGION) is None


def test_more_than_three_trailing_bullets_is_still_a_dropped_content_error():
    slide = parse_deck_slides(
        "<!-- layout: content -->\n# Chart\n"
        "```diagram\n"
        "type: c4-context\n"
        "elements:\n"
        "  - {id: a, kind: system, label: Alpha}\n"
        "```\n\n"
        "- One\n- Two\n- Three\n- Four\n"
    )[0]
    message = content_lead_error(slide, BODY_REGION)
    assert message is not None
    assert "4 bullets" in message
    assert "after the diagram" in message


def test_trailing_text_is_drawn_under_the_figure_in_the_full_deck(built_fixture: Path):
    prs = Presentation(str(built_fixture / "draft.pptx"))
    slide = next(
        slide
        for slide in prs.slides
        if any(
            shape.has_text_frame and "The shift walks the same steps" in shape.text_frame.text
            for shape in slide.shapes
        )
    )
    trailing = shape_named(slide, "Content trailing")
    assert "One depot first, then a wave" in trailing.text_frame.text
    figures = [
        shape
        for shape in slide.shapes
        if shape.name.startswith("Diagram") or getattr(shape, "has_table", False)
    ]
    assert trailing.top >= max(shape.top + shape.height for shape in figures)


def test_trailing_text_is_drawn_under_the_figure_in_a_condensed_panel(built_fixture: Path):
    prs = Presentation(str(built_fixture / "draft.condensed.pptx"))
    sheet = prs.slides[2]
    trailing = shape_named(sheet, "Panel 1 trailing")
    assert "One depot first, then a wave" in trailing.text_frame.text
    panel = shape_named(sheet, "Panel 1")
    assert trailing.top + trailing.height <= panel.top + panel.height


# ---------------------------------------------------------------------------
# Review 1: a condensed table never splits a word
# ---------------------------------------------------------------------------

# Invented, the shape of the real case's table: four columns and long cells in
# a 55 % panel. The first column is drawn bold and the header in the display
# font, which is what the layout must measure.
FOUR_COLUMN_TABLE = [
    ("Criterion", "Managed containers", "Self-run cluster", "Notes"),
    (
        "Confluent placement",
        "Native consumers with the existing offsets",
        "Native consumers with the existing offsets",
        "Stream consumers stay in place during the move",
    ),
    (
        "Compute",
        "Low operational load for the platform team",
        "High operational load for the platform team",
        "Sized for the peak week and the replay",
    ),
    (
        "Network and egress",
        "Full image reuse from the current registry",
        "Full image reuse from the current registry",
        "Two gateways allowlisted before the move",
    ),
    (
        "Identity and secrets",
        "Managed rotation with the platform policy",
        "Local rotation with a manual schedule",
        "Rotation stays manual until the review",
    ),
    (
        "Depot inventory",
        "Batched inventory from every depot link",
        "Realtime inventory from every depot link",
        "Reconciliation nightly with the baseline",
    ),
    (
        "Route matching",
        "Stream matching with the same offsets",
        "Stream matching with the same offsets",
        "Same offsets kept through the move",
    ),
    (
        "Notifier delivery",
        "Managed delivery with duplicate collapse",
        "Local delivery with duplicate collapse",
        "Duplicate collapse stays in the notifier",
    ),
    (
        "Replay harness",
        "Shared harness with the same fixtures",
        "Shared harness with the same fixtures",
        "Baseline comparison before the cutover",
    ),
    (
        "Rollback",
        "Short window keeps",
        "Long window keeps",
        "Old offsets kept",
    ),
]


def markdown_table(rows) -> str:
    lines = ["| " + " | ".join(rows[0]) + " |", "| " + " | ".join(":---" for _ in rows[0]) + " |"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows[1:])
    return "\n".join(lines)


def resolver_for(deck_project: Path) -> FontResolver:
    draft = write_deck(deck_project, "table-probe", "<!-- layout: title -->\n# Cover\n")
    ir = parse_draft_markdown(draft, root=deck_project)
    return FontResolver(open_base_presentation(profile_for(ir), deck_project))


def test_a_half_point_table_size_measures_words_at_the_drawn_width(deck_project: Path):
    resolver = resolver_for(deck_project)
    rounded = measured_width_pt("placement", 10.5, resolver, bold=True)
    exact = exact_width_pt("placement", 10.5, resolver, bold=True)
    # The old measurement loaded the 10 pt face for a 10.5 pt word.
    assert exact > rounded * 1.03


def test_condensed_table_columns_keep_two_percent_headroom(deck_project: Path):
    resolver = resolver_for(deck_project)
    rows = [list(row) for row in FOUR_COLUMN_TABLE]
    widths, _heights, fits = _condensed_table_layout(
        rows, int(430 * 12700), 10.5, resolver, comparison=True
    )
    assert fits
    longest = max(
        exact_width_pt(
            word, 10.5, resolver, bold=True, is_title=row_index == 0
        )
        for row_index, row in enumerate(FOUR_COLUMN_TABLE)
        for word in plain_text(row[0]).split()
    )
    inner_pt = widths[0] / 12700 - 2 * 7.2
    assert inner_pt >= longest * 1.02


def test_condensed_table_measures_the_header_in_the_display_font(deck_project: Path):
    resolver = resolver_for(deck_project)
    resolver.major = "DejaVu Sans"
    resolver.minor = "Liberation Sans"
    resolver._files.clear()
    resolver._fonts.clear()
    display = exact_width_pt("containers", 10.5, resolver, bold=True, is_title=True)
    body = exact_width_pt("containers", 10.5, resolver, bold=True, is_title=False)
    assert display > body * 1.05

    rows = [list(row) for row in FOUR_COLUMN_TABLE]
    widths, _heights, fits = _condensed_table_layout(
        rows, int(430 * 12700), 10.5, resolver, comparison=True
    )
    assert fits
    inner_pt = widths[1] / 12700 - 2 * 7.2
    assert inner_pt >= display * 1.02


def test_a_four_column_table_in_a_55_percent_panel_never_splits_a_word(
    deck_project: Path,
):
    body = (
        "<!-- layout: section -->\n# 1 · Choosing the route\nWhich tables the route must serve\n\n"
        "---\n"
        "<!-- layout: comparison -->\n# The managed container platform changes the least\n"
        "<!-- condensed: beside width=55% -->\n\n"
        + markdown_table(FOUR_COLUMN_TABLE)
        + "\n\n---\n"
        "<!-- layout: content -->\n# What stays true\n<!-- condensed: beside -->\n\n"
        "- One event per scan\n- Same payload shape\n- Rollback keeps offsets\n"
    )
    draft = write_deck(deck_project, "table-55", body, variants="[full, condensed]")
    build = runner.invoke(app, ["build", str(draft.parent)])
    assert build.exit_code == 0, build.output

    ir = parse_draft_markdown(draft, root=deck_project)
    base = open_base_presentation(profile_for(ir), deck_project)
    resolver = FontResolver(base)
    slides = parse_deck_slides(deck_markdown(ir, deck_project))
    sheet = group_condensed_sheets(prepare_variant_slides(slides, "condensed"))[0]
    geometry = condensed_sheet_geometry(
        base, sheet.title, sheet.kicker, resolver, font_scale=1.0
    )
    layout = plan_sheet(
        sheet,
        geometry.body,
        lambda member, width, body_pt: condensed_panel_measure(
            member, width, body_pt, False, resolver
        ),
    )
    # The sheet lands on a half point, where the old measurement rounded down.
    assert layout.body_pt == pytest.approx(10.5)
    table_panel = layout.panels[0]
    widths, _heights, fits = _condensed_table_layout(
        table_panel.slide.table_rows,
        table_panel.content_region[2],
        layout.body_pt,
        resolver,
        comparison=True,
    )
    assert fits
    longest = max(
        exact_width_pt(word, layout.body_pt, resolver, bold=True)
        for row in FOUR_COLUMN_TABLE[1:]
        for word in plain_text(row[0]).split()
    )
    assert widths[0] / 12700 - 2 * 7.2 >= longest * 1.02

    # A split word would not appear as a whole token in the PDF text.
    reader = pypdf.PdfReader(str(draft.parent / "draft.condensed.pdf"))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    for word in ("Confluent", "placement", "allowlisted", "egress", "Identity", "secrets"):
        assert word in text, word


# ---------------------------------------------------------------------------
# The fixture: sheet 2 of the case, invented content
# ---------------------------------------------------------------------------


def test_fixture_builds_both_variants_and_validates_clean(built_fixture: Path):
    assert (built_fixture / "draft.pptx").is_file()
    assert (built_fixture / "draft.condensed.pptx").is_file()
    report = api.validate(built_fixture).context["report"]
    errors = [issue for issue in report.issues if issue.level == "error"]
    assert not errors, errors
    assert not [
        issue for issue in report.issues if issue.rule == "deck_condensed_content_dropped"
    ]
    previews = sorted((built_fixture / "previews").glob("draft.condensed-*.png"))
    assert previews
    assert (built_fixture / "previews" / "draft.condensed-2.png").is_file()


def test_fixture_sheet_two_matches_the_case_layout(built_fixture: Path):
    prs = Presentation(str(built_fixture / "draft.condensed.pptx"))
    sheet = prs.slides[1]
    table = panel_for_heading(sheet, "1 · Options")
    cards = panel_for_heading(sheet, "1 · Archetypes")
    diagram = panel_for_heading(sheet, "1 · Deployment")
    assert table.left == cards.left and table.width == cards.width
    assert table.top + table.height <= cards.top
    assert diagram.left >= table.left + table.width
    assert diagram.top == table.top
    assert diagram.top + diagram.height >= cards.top + cards.height
    # Five archetype cards on one row, each at least 8 pt.
    card_shapes = [
        shape for shape in sheet.shapes
        if shape.name.startswith("Card ") and shape.name.split()[-1].isdigit()
    ]
    assert len(card_shapes) == 5
    assert len({shape.top for shape in card_shapes}) == 1
    for shape in sheet.shapes:
        if not shape.has_text_frame:
            continue
        for paragraph in shape.text_frame.paragraphs:
            for run in paragraph.runs:
                if run.font.size is not None and run.text.strip():
                    assert run.font.size.pt >= MIN_BODY_PT - 1e-6


def test_fixture_geometry_keeps_panels_inside_the_slide_and_apart(built_fixture: Path):
    prs = Presentation(str(built_fixture / "draft.condensed.pptx"))
    width, height = prs.slide_width, prs.slide_height
    tolerance = Emu(2)
    for index, slide in enumerate(prs.slides, start=1):
        for shape in slide.shapes:
            assert shape.left >= -tolerance, (index, shape.name)
            assert shape.top >= -tolerance, (index, shape.name)
            assert shape.left + shape.width <= width + tolerance, (index, shape.name)
            assert shape.top + shape.height <= height + tolerance, (index, shape.name)
        panels = panel_shapes(slide)
        for first in range(len(panels)):
            for second in range(first + 1, len(panels)):
                a, b = panels[first], panels[second]
                overlaps = (
                    a.left < b.left + b.width
                    and b.left < a.left + a.width
                    and a.top < b.top + b.height
                    and b.top < a.top + a.height
                )
                assert not overlaps, (index, a.name, b.name)


# ---------------------------------------------------------------------------
# Review 2: diagram height, variant region mapping and slide numbering
# ---------------------------------------------------------------------------

UNIT_CHART = """```diagram
type: units
id: pod-shift
title: "Pods per cloud at each cutover step"
unit: "one pod"
note: "illustrative"
steps: ["0 start", "1 canary", "2 half", "3 most", "4 done"]
series:
  - {label: "Azure", counts: [4, 3, 2, 1, 0]}
  - {label: "GCP", counts: [0, 1, 2, 3, 4]}
```"""


def test_a_condensed_units_panel_uses_its_natural_height_and_draws_top_aligned(
    deck_project: Path,
):
    body = (
        "<!-- layout: section -->\n# 1 · Moving the workers\nThe pod shift on one sheet\n\n"
        "---\n"
        "<!-- layout: content -->\n# Only the workers move\n\n"
        "- The stream and the gateways stay\n"
        "- Every depot keeps its upload window\n"
        "- Rollback is rehearsed before the freeze\n\n"
        "---\n"
        "<!-- layout: content -->\n# Pods move one step at a time\n\n"
        + UNIT_CHART
        + "\n\n"
        "- One depot first, then a wave\n"
        "- Rollback keeps the same offsets\n"
        "- Old runtime scaled to zero after a week\n\n"
        "---\n"
        "<!-- layout: content -->\n# What the shift keeps\n<!-- condensed: beside width=56% -->\n\n"
        "- Same payload shape\n- Same offsets on rollback\n- Duplicate scans collapse\n"
    )
    draft = write_deck(deck_project, "units-panel", body, variants="[full, condensed]")
    build = runner.invoke(app, ["build", str(draft.parent)])
    assert build.exit_code == 0, build.output
    report = api.validate(draft.parent).context["report"]
    assert not [issue for issue in report.issues if issue.level == "error"]
    assert not [
        issue for issue in report.issues if issue.rule == "deck_condensed_overflow"
    ]

    ir = parse_draft_markdown(draft, root=deck_project)
    base = open_base_presentation(profile_for(ir), deck_project)
    resolver = FontResolver(base)
    slides = parse_deck_slides(deck_markdown(ir, deck_project))
    sheet = group_condensed_sheets(prepare_variant_slides(slides, "condensed"))[0]
    geometry = condensed_sheet_geometry(
        base, sheet.title, sheet.kicker, resolver, font_scale=1.0
    )
    layout = plan_sheet(
        sheet,
        geometry.body,
        lambda member, width, body_pt: condensed_panel_measure(
            member, width, body_pt, False, resolver
        ),
    )
    assert layout.rows == 2
    assert not layout.overflow
    panel = next(panel for panel in layout.panels if panel.slide.diagram_count)
    assert panel.body_pt == pytest.approx(12.0)
    # The units panel sits in the 44 % column of the bottom row.
    assert panel.width < layout.panels[0].width

    content_width = panel.content_region[2]
    required = _condensed_diagram_required(panel.slide, content_width)
    regions = condensed_panel_regions(
        panel.slide, panel.content_region, panel.body_pt, False, resolver
    )
    assert regions.trailing is not None
    scene = build_scene(
        parse_diagram(panel.slide.diagram_source),
        caption=False,
        region=region_size_pt(regions.primary),
    )
    natural = int(Pt(scene.height * min(1.0, content_width / 12700 / scene.width)))
    # The old fixed 1.85 in minimum measured taller than the drawing; the
    # panel now asks only for the scene's own aspect at this width.
    assert required < _CONDENSED_MIN_DIAGRAM
    assert required == pytest.approx(natural + int(Pt(10.0)), abs=2)

    # Drawn top-aligned under the heading: no blank band above the chart.
    prs = Presentation(str(draft.parent / "draft.condensed.pptx"))
    sheet_slide = prs.slides[0]
    diagram_shapes = [
        shape for shape in sheet_slide.shapes if shape.name.startswith("Diagram")
    ]
    assert diagram_shapes
    top = min(shape.top for shape in diagram_shapes)
    assert top >= regions.primary[1] - Emu(2)
    assert top - regions.primary[1] <= Pt(30)


def test_condensed_only_and_omit_diagrams_do_not_shift_other_regions(deck_project: Path):
    body = (
        "<!-- layout: title -->\n# Region mapping\nInvented deck\n\n"
        "---\n"
        "<!-- layout: content -->\n# Optimize the cutover\n<!-- condensed: only -->\n\n"
        "```diagram\n"
        "type: c4-context\n"
        "id: deck-optimize\n"
        "elements:\n"
        "  - {id: ops, kind: system, label: \"Ops console\"}\n"
        "```\n\n"
        "---\n"
        "<!-- layout: section -->\n# 1 · The move\nOne sheet\n\n"
        "---\n"
        "<!-- layout: content -->\n# The move in order\n\n"
        "```diagram\n"
        "type: c4-context\n"
        "id: deck-deploy\n"
        "elements:\n"
        "  - {id: a, kind: system, label: \"Alpha\"}\n"
        "```\n\n"
        "---\n"
        "<!-- layout: content -->\n# After the move\n\n"
        "```diagram\n"
        "type: c4-context\n"
        "id: deck-after\n"
        "elements:\n"
        "  - {id: b, kind: system, label: \"Beta\"}\n"
        "```\n"
    )
    draft = write_deck(deck_project, "diagram-regions", body, variants="[full, condensed]")
    build = runner.invoke(app, ["build", str(draft.parent)])
    assert build.exit_code == 0, build.output

    ir = parse_draft_markdown(draft, root=deck_project)
    blocks = find_diagram_blocks(ir.markdown_content)
    assert len(blocks) == 3
    for variant in ("full", "condensed"):
        regions = deck_diagram_regions(ir, deck_project, variant)
        for block in blocks:
            diagram_id = getattr(parse_diagram(block.source), "id", None)
            line = ir.body_line_offset + block.line
            region, warning = regions.resolve(diagram_id=diagram_id, line=line)
            assert warning is None, (variant, diagram_id, warning)
            assert region[0] > 0 and region[1] > 0
            assert regions.resolve(diagram_id=None, line=line)[1] is None

    report = api.validate(draft.parent).context["report"]
    assert not [
        issue for issue in report.issues if issue.rule == "deck_diagram_region"
    ]


def test_full_warnings_number_slides_as_the_full_deck_shows_them(deck_project: Path):
    bullets = "\n".join(f"- Item {index}" for index in range(1, 8))
    body = (
        "<!-- layout: title -->\n# Numbering\nInvented deck\n\n"
        "---\n"
        "<!-- layout: content -->\n# A condensed-only band\n<!-- condensed: only -->\n\n"
        + bullets
        + "\n\n---\n"
        "<!-- layout: content -->\n# The last full slide\n\n"
        + bullets
        + "\n"
    )
    draft = write_deck(deck_project, "slide-numbers", body, variants="[full, condensed]")
    build = runner.invoke(app, ["build", str(draft.parent)])
    assert build.exit_code == 0, build.output
    report = api.validate(draft.parent).context["report"]
    messages = [
        issue.message
        for issue in report.issues
        if issue.rule == "deck_too_many_bullets"
    ]
    assert any(message.startswith("Slide 2 has 7 bullets") for message in messages), messages
    assert any(
        message.startswith("Condensed-only slide has 7 bullets") for message in messages
    ), messages
    assert not any(message.startswith("Slide 3 has 7 bullets") for message in messages)


def test_sheet_within_a_point_of_its_body_fits() -> None:
    """A sheet that misses by about a point stays at its size, without an error."""
    from docforge.renderers.deck_condensed import FIT_TOLERANCE_EMU, PanelMeasure

    body = (
        "<!-- layout: section -->\n# 1 · Part\n\n---\n\n"
        "<!-- layout: content -->\n## Top panel\n\n- one\n\n---\n\n"
        "<!-- layout: content -->\n## Bottom panel\n\n- two\n"
    )
    slides = parse_deck_slides(body)
    sheet = group_condensed_sheets(prepare_variant_slides(slides, "condensed"))[0]
    height = int(4 * 914400)
    region = (0, 0, int(8 * 914400), height)

    def measure(excess: int):
        def panel(member, width, body_pt):
            # Each row asks for half the body, gap included, plus the excess.
            need = (height - 45720) // 2 + excess
            return PanelMeasure(required=need, heading_height=0, content_height=need)

        return panel

    near = plan_sheet(sheet, region, measure(FIT_TOLERANCE_EMU // 2))
    assert not near.overflow
    assert near.body_pt == pytest.approx(12.0)

    far = plan_sheet(sheet, region, measure(FIT_TOLERANCE_EMU * 3))
    assert far.overflow
