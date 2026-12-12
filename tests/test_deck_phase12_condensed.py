"""Phase 12 (12a) tests: the condensed variant, sheet grouping and composition."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu
from support import builtin_templates
from typer.testing import CliRunner

from docforge import api
from docforge.cli import app
from docforge.deck import (
    CondensedSheet,
    DeckSyntaxError,
    group_condensed_sheets,
    parse_deck_slides,
    prepare_variant_slides,
    variant_artifact_path,
)
from docforge.design import current_tokens
from docforge.profiles import profile_for
from docforge.renderers.base import DraftError, parse_draft_markdown
from docforge.renderers.deck_condensed import MIN_BODY_PT, plan_sheet
from docforge.renderers.pptx_renderer import (
    FontResolver,
    PptxRenderer,
    _condensed_chevron_margins,
    _condensed_gate_height,
    _condensed_table_layout,
    _condensed_table_required,
    _condensed_timeline_required,
    condensed_panel_measure,
    condensed_sheet_geometry,
    measured_lines,
    measured_width_pt,
    open_base_presentation,
)
from docforge.sources import deck_markdown

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "decks" / "phase12" / "draft.md"
DENSE_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "decks" / "phase12" / "dense" / "draft.md"
runner = CliRunner()

FULL_SLIDES = 17
CONDENSED_SLIDES = 8


def write_deck(
    project: Path,
    slug: str,
    body: str,
    *,
    variants: str = "[full]",
    extra_frontmatter: str = "",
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
        f"{extra_frontmatter}"
        "---\n\n"
    )
    draft = folder / "draft.md"
    draft.write_text(frontmatter + body, encoding="utf-8")
    return draft


def shape_named(slide, name: str):
    return next(shape for shape in slide.shapes if shape.name == name)


def slide_text(slide) -> str:
    return "\n".join(
        shape.text_frame.text
        for shape in slide.shapes
        if shape.has_text_frame and shape.text_frame.text.strip()
    )


def render_condensed(project: Path, draft: Path, variant: str = "condensed") -> Presentation:
    output = draft.parent / f"draft.{variant}.pptx"
    ir = parse_draft_markdown(draft, root=project)
    result = PptxRenderer().render_variant(ir, output, variant=variant)
    assert result.success, result.error_message
    return Presentation(str(output))


@pytest.fixture(scope="module")
def deck_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    project = tmp_path_factory.mktemp("phase12-condensed")
    templates = project / "templates" / "presentation"
    templates.mkdir(parents=True)
    shutil.copy2(builtin_templates() / "presentation" / "base.pptx", templates / "base.pptx")
    return project


@pytest.fixture(scope="module")
def built_fixture(deck_project: Path) -> Path:
    folder = deck_project / "workspace" / "presentation" / "phase12"
    folder.mkdir(parents=True)
    shutil.copy2(FIXTURE, folder / "draft.md")
    result = runner.invoke(app, ["build", str(folder)])
    assert result.exit_code == 0, result.output
    return folder


@pytest.fixture(scope="module")
def built_dense_fixture(deck_project: Path) -> Path:
    folder = deck_project / "workspace" / "presentation" / "dense"
    folder.mkdir(parents=True)
    shutil.copy2(DENSE_FIXTURE, folder / "draft.md")
    result = runner.invoke(app, ["build", str(folder)])
    assert result.exit_code == 0, result.output
    return folder


def assert_condensed_geometry(folder: Path) -> None:
    prs = Presentation(str(folder / "draft.condensed.pptx"))
    width, height = prs.slide_width, prs.slide_height
    tolerance = Emu(2)
    for index, slide in enumerate(prs.slides, start=1):
        for shape in slide.shapes:
            assert shape.left >= -tolerance, (index, shape.name, shape.left)
            assert shape.top >= -tolerance, (index, shape.name, shape.top)
            assert shape.left + shape.width <= width + tolerance, (index, shape.name)
            assert shape.top + shape.height <= height + tolerance, (index, shape.name)
            if not shape.has_text_frame:
                continue
            for paragraph in shape.text_frame.paragraphs:
                for run in paragraph.runs:
                    size = run.font.size
                    if size is not None and run.text.strip():
                        assert size.pt >= MIN_BODY_PT - 1e-6, (
                            index,
                            shape.name,
                            size.pt,
                            run.text,
                        )


# ---------------------------------------------------------------------------
# R1: variants
# ---------------------------------------------------------------------------


def test_variant_artifact_names():
    root = Path("draft.pptx")
    assert variant_artifact_path(root, "full").name == "draft.pptx"
    assert variant_artifact_path(root, "share").name == "draft.share.pptx"
    assert variant_artifact_path(root, "condensed").name == "draft.condensed.pptx"
    assert (
        variant_artifact_path(root, "condensed-share").name
        == "draft.condensed.share.pptx"
    )


def test_unknown_variant_error_lists_the_four_names(deck_project: Path):
    draft = write_deck(deck_project, "bad-variant", "# Title\n", variants="[dense]")
    with pytest.raises(DraftError) as caught:
        parse_draft_markdown(draft, root=deck_project)
    message = str(caught.value)
    for name in ("full", "share", "condensed", "condensed-share"):
        assert name in message


def test_only_and_omit_filter_by_variant():
    slides = parse_deck_slides(
        "<!-- layout: content -->\n# Only sheet\n<!-- condensed: only -->\nText\n"
        "---\n"
        "<!-- layout: content -->\n# Omitted\n<!-- condensed: omit -->\nText\n"
        "---\n"
        "<!-- layout: content -->\n# Always\nText\n"
    )
    full = prepare_variant_slides(slides, "full")
    assert [slide.title for slide in full] == ["Omitted", "Always"]
    condensed = prepare_variant_slides(slides, "condensed")
    assert [slide.title for slide in condensed] == ["Only sheet", "Always"]


def test_condensed_share_drops_private_slides_and_notes():
    slides = parse_deck_slides(
        "<!-- layout: content -->\n# Public\nText\n\nNote:\nPrivate words\n"
        "---\n"
        "<!-- layout: content -->\n# Secret\n<!-- private -->\nText\n"
    )
    prepared = prepare_variant_slides(slides, "condensed-share")
    assert [slide.title for slide in prepared] == ["Public"]
    assert prepared[0].notes == ""


# ---------------------------------------------------------------------------
# R2: directives and grouping
# ---------------------------------------------------------------------------


def test_directives_parse_into_flags():
    slide = parse_deck_slides(
        "<!-- layout: content -->\n# Panel\n"
        "<!-- condensed: beside width=40% -->\n"
        "<!-- condensed: no-heading -->\n"
        "Text\n"
    )[0]
    assert slide.condensed_beside is True
    assert slide.condensed_beside_width == pytest.approx(0.40)
    assert slide.condensed_no_heading is True


def test_order_directive_reorders_panels_before_rows():
    slide = parse_deck_slides(
        "<!-- layout: content -->\n# Panel\n<!-- condensed: order=1 -->\nText\n"
    )[0]
    assert slide.condensed_order == 1
    slides = parse_deck_slides(
        "<!-- layout: section -->\n# 1 · Part\nSub\n"
        "---\n"
        "<!-- layout: content -->\n# First\n<!-- condensed: order=2 -->\nA\n"
        "---\n"
        "<!-- layout: content -->\n# Second\n<!-- condensed: order=1 -->\nB\n"
    )
    sheet = group_condensed_sheets(prepare_variant_slides(slides, "condensed"))[0]
    assert [member.title for member in sheet.members] == ["Second", "First"]


@pytest.mark.parametrize(
    "directive",
    [
        "<!-- condensed: omit -->\n<!-- condensed: only -->",
        "<!-- condensed: keep -->\n<!-- condensed: beside -->",
        "<!-- condensed: width=40% -->",
        "<!-- condensed: squeeze -->",
    ],
)
def test_contradictory_or_unknown_directives_fail_with_line(directive: str):
    markdown = f"<!-- layout: content -->\n# Panel\n{directive}\nText\n"
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(markdown)
    assert caught.value.line >= 1


def test_grouping_sheet_title_kicker_notes_and_kept_slides():
    slides = parse_deck_slides(
        "<!-- layout: title -->\n# Cover\nSubtitle\n"
        "---\n"
        "<!-- layout: section -->\n# 1 · Getting started\nWhat changes\n\nNote:\nSection note\n"
        "---\n"
        "<!-- layout: cards -->\n# Member one\n## A\n- x\n\nNote:\nMember note\n"
        "---\n"
        "<!-- layout: content -->\n# Kept\n<!-- condensed: keep -->\nKept text\n"
        "---\n"
        "<!-- layout: closing -->\n# End\nSub\n"
    )
    items = group_condensed_sheets(prepare_variant_slides(slides, "condensed"))
    assert not isinstance(items[0], CondensedSheet)
    sheet = items[1]
    assert isinstance(sheet, CondensedSheet)
    assert sheet.kicker == "1 · Getting started"
    assert sheet.title == "What changes"
    assert [member.title for member in sheet.members] == ["Member one"]
    assert [kept.title for kept in sheet.standalone] == ["Kept"]
    assert sheet.notes.splitlines() == ["Section note", "Member one", "Member note"]


def test_appendix_stays_flat_after_the_divider():
    slides = parse_deck_slides(
        "<!-- layout: section -->\n# 1 · Part\nSub\n"
        "---\n"
        "<!-- layout: content -->\n# Member\nText\n"
        "---\n"
        "<!-- layout: appendix -->\n# Appendix\nReference\n"
        "---\n"
        "<!-- layout: content -->\n# A1\nText\n"
    )
    items = group_condensed_sheets(prepare_variant_slides(slides, "condensed"))
    assert len(items) == 3
    assert isinstance(items[0], CondensedSheet)
    assert not isinstance(items[1], CondensedSheet)
    assert not isinstance(items[2], CondensedSheet)


def test_condensed_share_builds_named_artifacts_without_notes(deck_project: Path):
    draft = write_deck(
        deck_project,
        "share-only",
        "<!-- layout: title -->\n# Cover\nSub\n\nNote:\nPrivate\n"
        "---\n"
        "<!-- layout: section -->\n# 1 · Part\nSub\n"
        "---\n"
        "<!-- layout: content -->\n# Panel\nText\n",
        variants="[full, condensed-share]",
    )
    build = runner.invoke(app, ["build", str(draft.parent)])
    assert build.exit_code == 0, build.output
    share_pptx = draft.parent / "draft.condensed.share.pptx"
    share_pdf = draft.parent / "draft.condensed.share.pdf"
    assert share_pptx.is_file() and share_pdf.is_file()
    prs = Presentation(str(share_pptx))
    assert len(prs.slides) == 2
    assert all(not slide.has_notes_slide for slide in prs.slides)


# ---------------------------------------------------------------------------
# R3/R5: the fixture builds and composes clean sheets
# ---------------------------------------------------------------------------


def test_fixture_builds_both_variants(built_fixture: Path):
    full = built_fixture / "draft.pptx"
    condensed = built_fixture / "draft.condensed.pptx"
    assert full.is_file()
    assert condensed.is_file()
    assert (built_fixture / "draft.condensed.pdf").is_file()
    assert len(Presentation(str(full)).slides) == FULL_SLIDES
    assert len(Presentation(str(condensed)).slides) == CONDENSED_SLIDES


def test_condensed_notes_join_the_section_and_its_members(built_fixture: Path):
    prs = Presentation(str(built_fixture / "draft.condensed.pptx"))
    notes = prs.slides[2].notes_slide.notes_text_frame.text
    assert "Set the baseline before arguing about the move." in notes
    assert "Six constraints shape every option" in notes
    assert "Every constraint has an owner" in notes


def test_condensed_sheets_have_no_small_text_and_nothing_off_slide(built_fixture: Path):
    assert_condensed_geometry(built_fixture)


def test_dense_fixture_builds_and_validates_clean(built_dense_fixture: Path):
    prs = Presentation(str(built_dense_fixture / "draft.condensed.pptx"))
    assert len(prs.slides) == 5
    result = runner.invoke(app, ["validate", str(built_dense_fixture)])
    assert result.exit_code == 0, result.output
    report = api.validate(built_dense_fixture).context["report"]
    assert not [issue for issue in report.issues if issue.level == "error"]
    assert_condensed_geometry(built_dense_fixture)


def test_dense_cards_with_the_same_kicker_merge_into_one_grid(built_dense_fixture: Path):
    prs = Presentation(str(built_dense_fixture / "draft.condensed.pptx"))
    slide = prs.slides[1]
    panels = [
        shape
        for shape in slide.shapes
        if shape.name.startswith("Panel ") and shape.name.split()[-1].isdigit()
    ]
    cards = [
        shape
        for shape in slide.shapes
        if shape.name.startswith("Card ") and shape.name.split()[-1].isdigit()
    ]
    assert len(panels) == 2
    assert len(cards) == 6


def test_dense_table_draws_every_row_with_wrapped_heights(built_dense_fixture: Path):
    prs = Presentation(str(built_dense_fixture / "draft.condensed.pptx"))
    tables = [
        shape.table
        for slide in prs.slides
        for shape in slide.shapes
        if getattr(shape, "has_table", False) and shape.has_table
    ]
    assert tables
    table = tables[0]
    assert len(table.rows) == 5
    assert all(row.height > 0 for row in table.rows)


def test_dense_timeline_details_stay_inside_their_cards(built_dense_fixture: Path):
    prs = Presentation(str(built_dense_fixture / "draft.condensed.pptx"))
    slide = next(
        slide
        for slide in prs.slides
        if any(shape.name.startswith("Timeline detail card ") for shape in slide.shapes)
    )
    cards = {
        shape.name: shape
        for shape in slide.shapes
        if shape.name.startswith("Timeline detail card ")
    }
    details = {
        shape.name: shape
        for shape in slide.shapes
        if shape.name.startswith("Timeline phase details ")
    }
    assert cards and details
    for name, detail in details.items():
        index = name.rsplit(" ", 1)[-1]
        card = cards[f"Timeline detail card {index}"]
        assert detail.top + detail.height <= card.top + card.height + Emu(2)


def test_panel_frames_do_not_overlap(built_fixture: Path):
    prs = Presentation(str(built_fixture / "draft.condensed.pptx"))
    for index, slide in enumerate(prs.slides, start=1):
        panels = [
            shape
            for shape in slide.shapes
            if shape.name.startswith("Panel ")
            and shape.name.split()[-1].isdigit()
        ]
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


def test_condensed_sheets_carry_the_step_ribbon(built_fixture: Path):
    prs = Presentation(str(built_fixture / "draft.condensed.pptx"))
    accent = RGBColor.from_string(
        current_tokens().color_value("accent").lstrip("#").upper()
    )
    expected = {2: {1, 2, 3}, 3: {4, 5}, 4: {6, 7}}
    for slide_index, active in expected.items():
        slide = prs.slides[slide_index]
        ribbons = [
            shape for shape in slide.shapes if shape.name.startswith("Step ribbon ")
        ]
        assert len(ribbons) == 7
        covered = {
            int(shape.name.split()[-1])
            for shape in ribbons
            if shape.fill.fore_color.rgb == accent
        }
        assert covered == active
        for first in range(len(ribbons)):
            for second in range(first + 1, len(ribbons)):
                a, b = ribbons[first], ribbons[second]
                assert (
                    a.left + a.width <= b.left
                    or b.left + b.width <= a.left
                ), (slide_index, a.name, b.name)
        ribbon_bottom = max(shape.top + shape.height for shape in ribbons)
        panels = [
            shape
            for shape in slide.shapes
            if shape.name.startswith("Panel ")
            and shape.name.split()[-1].isdigit()
        ]
        assert panels
        assert min(panel.top for panel in panels) >= ribbon_bottom


def test_validate_passes_and_writes_condensed_previews(built_fixture: Path):
    result = runner.invoke(app, ["validate", str(built_fixture)])
    assert result.exit_code == 0, result.output
    report = api.validate(built_fixture).context["report"]
    assert not [issue for issue in report.issues if issue.level == "error"]
    previews = sorted((built_fixture / "previews").glob("draft.condensed-*.png"))
    assert len(previews) == CONDENSED_SLIDES


def test_condensed_overflow_names_sheet_panel_and_fix(deck_project: Path):
    body = (
        "<!-- layout: section -->\n# 1 · Too much\nEvery card at once\n\n"
        "---\n"
        + "\n---\n".join(
            "<!-- layout: cards -->\n# Panel %d\n%s"
            % (
                number,
                "\n".join(
                    f"## Card {card}\n"
                    + "\n".join("- " + "word " * 10 for _ in range(4))
                    for card in range(3)
                ),
            )
            for number in range(1, 7)
        )
    )
    draft = write_deck(deck_project, "overflow-dense", body, variants="[full, condensed]")
    folder = draft.parent
    build = runner.invoke(app, ["build", str(folder)])
    assert build.exit_code == 0, build.output
    report = api.validate(folder).context["report"]
    overflow = [issue for issue in report.issues if issue.rule == "deck_condensed_overflow"]
    assert overflow
    message = overflow[0].message
    assert "Condensed sheet 'Every card at once'" in message
    assert "needs" in message and "the body has" in message
    assert "cut about" in message
    assert "Biggest panels:" in message
    assert "condensed: omit" in message


# ---------------------------------------------------------------------------
# Review 4: kept slides, empty sections, preserved content and measured geometry
# ---------------------------------------------------------------------------


def test_keep_renders_the_slide_right_after_its_sheet(deck_project: Path):
    body = (
        "<!-- layout: section -->\n# 1 · Part\nWhat changes\n\n"
        "---\n"
        "<!-- layout: content -->\n# Member\nMember text\n\n"
        "---\n"
        "<!-- layout: content -->\n<!-- condensed: keep -->\n# Kept slide\nKept text here\n\n"
        "---\n"
        "<!-- layout: closing -->\n# End\nThanks\n"
    )
    draft = write_deck(deck_project, "kept", body, variants="[full, condensed]")
    prs = render_condensed(deck_project, draft)

    texts = [slide_text(slide) for slide in prs.slides]
    sheet = next(index for index, text in enumerate(texts) if "1 · Part" in text)
    kept = next(index for index, text in enumerate(texts) if "Kept slide" in text)
    assert kept == sheet + 1
    assert "Kept text here" in texts[kept]
    assert "Member text" in texts[sheet]


def test_section_without_members_stays_a_section_slide(deck_project: Path):
    body = (
        "<!-- layout: section -->\n# 1 · Empty part\nNothing under it\n\n"
        "---\n"
        "<!-- layout: closing -->\n# End\nThanks\n"
    )
    draft = write_deck(deck_project, "empty-part", body, variants="[full, condensed]")
    prs = render_condensed(deck_project, draft)

    names = [shape.name for shape in prs.slides[0].shapes]
    assert "Section subtitle" in names
    assert not any(name.startswith("Panel ") for name in names)


def test_section_body_becomes_the_first_sheet_panel(deck_project: Path):
    body = (
        "<!-- layout: section -->\n# 1 · Part\nWhat changes\n- Section body bullet that matters\n\n"
        "---\n"
        "<!-- layout: content -->\n# Member\nMember text\n"
    )
    draft = write_deck(deck_project, "section-body", body, variants="[full, condensed]")
    prs = render_condensed(deck_project, draft)

    slide = prs.slides[0]
    lead = shape_named(slide, "Panel 1 text")
    assert "Section body bullet that matters" in lead.text_frame.text
    member = shape_named(slide, "Panel 2 heading")
    assert member.text_frame.text == "Member"
    assert lead.top + lead.height <= member.top


def test_content_lead_and_source_are_drawn_around_the_table(deck_project: Path):
    body = (
        "<!-- layout: section -->\n# 1 · Part\nVolumes\n\n"
        "---\n"
        "<!-- layout: content -->\n# Volumes\nLead sentence that explains the table.\n\n"
        "| Region | Parcels |\n| --- | --- |\n| North | 120 |\n| South | 80 |\n\n"
        "Source: Internal ops report 2025\n"
    )
    draft = write_deck(deck_project, "lead-source", body, variants="[full, condensed]")
    prs = render_condensed(deck_project, draft)

    slide = prs.slides[0]
    lead = shape_named(slide, "Panel 1 lead")
    assert "Lead sentence that explains the table." in lead.text_frame.text
    table = next(shape for shape in slide.shapes if getattr(shape, "has_table", False))
    source = shape_named(slide, "Panel 1 source")
    assert "Source: Internal ops report 2025" in source.text_frame.text
    assert lead.top + lead.height <= table.top
    assert table.top + table.height <= source.top


def test_unbalanced_card_rows_are_drawn_at_their_measured_heights(deck_project: Path):
    dense_card = "\n".join(
        "- A long bullet that wraps over the card width several times to need more room"
        for _ in range(7)
    )
    body = (
        "<!-- layout: section -->\n# 1 · Part\nCards\n\n"
        "---\n"
        "<!-- layout: cards -->\n# Four cards\n"
        f"## Dense one\n{dense_card}\n\n"
        "## Short two\n- one\n\n"
        "## Short three\n- one\n\n"
        "## Short four\n- one\n"
    )
    draft = write_deck(deck_project, "unbalanced-cards", body, variants="[full, condensed]")
    prs = render_condensed(deck_project, draft)

    slide = prs.slides[0]
    first = shape_named(slide, "Card 1")
    third = shape_named(slide, "Card 3")
    assert first.height > third.height
    body_box = shape_named(slide, "Card 1 body")
    assert body_box.top + body_box.height <= first.top + first.height + Emu(2)


@pytest.mark.parametrize("body_size", [9.0, 12.0])
def test_condensed_text_is_drawn_at_the_measured_size_for_any_brand(
    deck_project: Path, body_size: float
):
    import json

    brand = deck_project / f"brand-{int(body_size)}.json"
    brand.write_text(json.dumps({"type": {"body_size_pt": body_size}}), encoding="utf-8")
    bullets = "\n".join(
        "- A dense bullet that wraps over the panel width more than once, "
        "forcing the sheet down to its smallest body size"
        for _ in range(80)
    )
    body = (
        "<!-- layout: section -->\n# 1 · Part\nDense\n\n"
        "---\n"
        f"<!-- layout: content -->\n# Dense text\n{bullets}\n"
    )
    draft = write_deck(
        deck_project,
        f"brand-{int(body_size)}",
        body,
        variants="[full, condensed]",
        extra_frontmatter=f"brand: '{brand.name}'\n",
    )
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
    prs = render_condensed(deck_project, draft)

    text = shape_named(prs.slides[0], "Panel 1 text")
    sizes = [
        run.font.size.pt
        for paragraph in text.text_frame.paragraphs
        for run in paragraph.runs
        if run.text.strip()
    ]
    heading = shape_named(prs.slides[0], "Panel 1 heading")
    heading_size = heading.text_frame.paragraphs[0].runs[0].font.size.pt
    assert layout.body_pt == MIN_BODY_PT
    assert sizes and all(size >= MIN_BODY_PT - 1e-6 for size in sizes)
    assert sizes[0] == pytest.approx(layout.body_pt)
    assert heading_size == pytest.approx(layout.body_pt * 1.18)


def test_beside_widths_must_leave_room_for_every_panel():
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: content -->\n# One\nText\n"
            "---\n"
            "<!-- layout: content -->\n# Two\n<!-- condensed: beside width=100% -->\nText\n"
        )
    assert "10% to 90%" in str(caught.value)

    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: content -->\n# One\nText\n"
            "---\n"
            "<!-- layout: content -->\n# Two\n<!-- condensed: beside width=60% -->\nText\n"
            "---\n"
            "<!-- layout: content -->\n# Three\n<!-- condensed: beside width=50% -->\nText\n"
        )
    assert "add up to 110%" in str(caught.value)


def test_condensed_table_measures_wrapped_cells_in_points(deck_project: Path):
    base = open_base_presentation(
        profile_for(
            parse_draft_markdown(
                write_deck(deck_project, "wrap-probe", "<!-- layout: title -->\n# Cover\n"),
                root=deck_project,
            )
        ),
        deck_project,
    )
    resolver = FontResolver(base)
    long_cell = (
        "A very long cell that certainly wraps across many lines at this narrow width " * 3
    )
    rows = [["Option", "Notes"], ["A", long_cell], ["B", "short"]]

    wide = _condensed_table_required(rows, int(9 * 914400), 10.0, resolver)
    narrow = _condensed_table_required(rows, int(2 * 914400), 10.0, resolver)

    assert narrow > wide * 2
    # One line per cell would give the same height at both widths.
    assert measured_lines(long_cell, 9 * 72, 10.0, resolver) > 1
    table = Presentation(str(builtin_templates() / "presentation" / "base.pptx"))
    slide = table.slides.add_slide(table.slide_layouts[6])
    shape = slide.shapes.add_table(1, 1, 0, 0, 100000, 100000)
    # The default cell margin the measurement subtracts (0.1 in per side).
    assert shape.table.cell(0, 0).margin_left == int(0.1 * 914400)
    assert shape.table.cell(0, 0).margin_right == int(0.1 * 914400)


def test_condensed_table_keeps_whole_words(built_dense_fixture: Path):
    prs = Presentation(str(built_dense_fixture / "draft.condensed.pptx"))
    resolver = FontResolver(prs)
    checked = 0
    for slide in prs.slides:
        for shape in slide.shapes:
            if not getattr(shape, "has_table", False) or not shape.has_table:
                continue
            table = shape.table
            for column in range(len(table.columns)):
                longest = 0.0
                for row in range(len(table.rows)):
                    cell = table.cell(row, column)
                    for paragraph in cell.text_frame.paragraphs:
                        bold = any(run.font.bold for run in paragraph.runs)
                        size = next(
                            (
                                run.font.size.pt
                                for run in paragraph.runs
                                if run.font.size is not None
                            ),
                            8.0,
                        )
                        for word in paragraph.text.split():
                            longest = max(
                                longest,
                                measured_width_pt(word, size, resolver, bold=bold),
                            )
                available = table.columns[column].width / 12700 - 2 * 7.2
                assert longest <= available + 0.5, (
                    slide.slide_id,
                    column,
                    longest,
                    available,
                )
                checked += 1
    assert checked >= 4


def test_condensed_table_drops_the_size_instead_of_splitting_words(deck_project: Path):
    words = ["Operational", "Deployment", "Constraint", "Proposal"]
    rows = [words]
    draft = write_deck(
        deck_project,
        "table-words",
        "<!-- layout: section -->\n# 1 · Part\nTable\n\n"
        "---\n"
        "<!-- layout: comparison -->\n# Words\n| "
        + " | ".join(words)
        + " |\n| "
        + " | ".join("---" for _ in words)
        + " |\n| "
        + " | ".join("short" for _ in words)
        + " |\n",
        variants="[full, condensed]",
    )
    ir = parse_draft_markdown(draft, root=deck_project)
    base = open_base_presentation(profile_for(ir), deck_project)
    resolver = FontResolver(base)
    width_pt = next(
        width
        for width in range(150, 600)
        if not _condensed_table_layout(
            rows, int((width - 2 * 0.08 * 72) * 12700), 12.0, resolver, comparison=True
        )[2]
        and _condensed_table_layout(
            rows, int((width - 2 * 0.08 * 72) * 12700), 8.0, resolver, comparison=True
        )[2]
    )
    width_emu = int(width_pt * 12700)
    slides = parse_deck_slides(deck_markdown(ir, deck_project))
    sheet = group_condensed_sheets(prepare_variant_slides(slides, "condensed"))[0]
    # Plan on a sheet whose only panel is the table, at the chosen width.
    table_slide = next(slide for slide in slides if slide.layout == "comparison")
    only = CondensedSheet(section=sheet.section, members=[table_slide])
    layout = plan_sheet(
        only,
        (0, 0, width_emu, int(914400 * 8)),
        lambda member, width, body_pt: condensed_panel_measure(
            member, width, body_pt, False, resolver
        ),
    )
    assert layout.body_pt < 12.0
    assert not layout.overflow
    widths, _heights, fits = _condensed_table_layout(
        table_slide.table_rows,
        width_emu - 2 * int(0.08 * 914400),
        layout.body_pt,
        resolver,
        comparison=True,
    )
    assert fits
    for column, word in enumerate(words):
        assert widths[column] / 12700 - 2 * 7.2 >= measured_width_pt(
            word, layout.body_pt, resolver, bold=True
        )


def test_condensed_chevrons_and_gates_use_their_text_margins(deck_project: Path):
    base = open_base_presentation(
        profile_for(parse_draft_markdown(
            write_deck(deck_project, "chevron-probe", "<!-- layout: title -->\n# Cover\n"),
            root=deck_project,
        )),
        deck_project,
    )
    resolver = FontResolver(base)
    width = int(6_000_000)
    count = 2
    col_w = (width - (count - 1) * int(0.10 * 914400)) // count
    candidates = [
        "Clarify the depot question that matters most",
        "List each constraint that survives the peak week",
        "Shape the options before anyone builds one",
    ]
    name = next(
        text
        for text in candidates
        if measured_lines(text, col_w / 12700, 10.0, resolver, bold=True) == 1
        and measured_lines(
            text, (col_w - _condensed_chevron_margins(0)) / 12700, 10.0, resolver, bold=True
        )
        > 1
    )
    slide = parse_deck_slides(
        f"<!-- layout: timeline -->\n# Plan\n- {name} | later\n"
        f"- Second phase | later\n"
    )[0]
    required = _condensed_timeline_required(slide, width, 10.0, resolver)
    two_lines = int((2 * 10.0 * 1.2 + 10.0) * 12700)
    assert required >= two_lines

    gate = "The depot inventory reconciliation must finish before this phase starts"
    gated = parse_deck_slides(
        f"<!-- layout: timeline -->\n# Plan\n"
        f"- One | later | gate G1: {gate}\n"
        f"- Two | later | gate G2: short\n"
    )[0]
    gate_required = _condensed_timeline_required(gated, width, 10.0, resolver)
    gate_height = max(
        _condensed_gate_height(phase, col_w, 10.0, resolver)
        for phase in gated.timeline_phases
    )
    assert gate_height > 0.26 * 72
    assert gate_required >= gate_height + int(0.5 * 914400) + int(0.10 * 914400)


def test_stale_variant_and_page_previews_are_cleared(built_fixture: Path):
    previews = built_fixture / "previews"
    stale = [
        previews / "draft.condensed.share-99.png",
        previews / "draft_page-99.png",
    ]
    for path in stale:
        path.write_bytes(b"stale")
    result = runner.invoke(app, ["validate", str(built_fixture)])
    assert result.exit_code == 0, result.output
    assert not any(path.exists() for path in stale)
    assert list(previews.glob("draft.condensed-*.png"))


def test_appendix_renumbers_after_an_omitted_slide(deck_project: Path):
    body = (
        "<!-- layout: section -->\n# 1 · Part\nSub\n\n"
        "---\n"
        "<!-- layout: content -->\n# Member\nText\n\n"
        "---\n"
        "<!-- layout: appendix -->\n# Appendix\nReference\n\n"
        "---\n"
        "<!-- layout: content -->\n<!-- condensed: omit -->\n# First appendix\nText\n\n"
        "---\n"
        "<!-- layout: content -->\n# Second appendix\nText\n"
    )
    draft = write_deck(deck_project, "appendix-omit", body, variants="[full, condensed]")
    ir = parse_draft_markdown(draft, root=deck_project)
    full_out = draft.parent / "draft.pptx"
    full_result = PptxRenderer().render_variant(ir, full_out, variant="full")
    assert full_result.success, full_result.error_message
    full = Presentation(str(full_out))
    full_labels = [
        shape.text_frame.text
        for slide in full.slides
        for shape in slide.shapes
        if shape.name == "Appendix number"
    ]
    assert full_labels == ["A1", "A2"]

    condensed = render_condensed(deck_project, draft)
    condensed_labels = [
        shape.text_frame.text
        for slide in condensed.slides
        for shape in slide.shapes
        if shape.name == "Appendix number"
    ]
    assert condensed_labels == ["A1"]
    appendix_slide = next(
        slide for slide in condensed.slides if "Second appendix" in slide_text(slide)
    )
    assert "A1" in slide_text(appendix_slide)


def test_condensed_draws_text_after_a_table_under_it(deck_project: Path):
    body = (
        "<!-- layout: section -->\n# 1 · Part\nSub\n\n"
        "---\n"
        "<!-- layout: content -->\n# Table with a tail\n"
        "| Region | Parcels |\n| --- | --- |\n| North | 120 |\n\n"
        "Text after the table is drawn under it.\n"
    )
    draft = write_deck(deck_project, "trailing-table", body, variants="[full, condensed]")
    build = runner.invoke(app, ["build", str(draft.parent)])
    assert build.exit_code == 0, build.output
    report = api.validate(draft.parent).context["report"]
    warnings = [
        issue for issue in report.issues if issue.rule == "deck_condensed_content_dropped"
    ]
    assert not warnings
    prs = Presentation(str(draft.parent / "draft.condensed.pptx"))
    slide = prs.slides[0]
    trailing = shape_named(slide, "Panel 1 trailing")
    assert "Text after the table is drawn under it." in trailing.text_frame.text
    table = next(shape for shape in slide.shapes if getattr(shape, "has_table", False))
    assert trailing.top >= table.top + table.height
