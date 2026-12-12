"""Phase 12c (12c-2) tests: timeline groups, open-ended phases and the deck fixture."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.util import Emu, Pt
from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app
from docforge.deck import (
    DeckSyntaxError,
    parse_deck_slides,
    timeline_bar_segments,
    timeline_card_lines,
)
from docforge.renderers.deck_condensed import MIN_BODY_PT

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "decks" / "phase12c" / "timeline" / "draft.md"
runner = CliRunner()

TIMELINE_SLIDE = 2  # zero-based: title, section, timeline, cutover, closing
CUTOVER_SLIDE = 3


def deck_project(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    templates = project / "templates" / "presentation"
    templates.mkdir(parents=True)
    shutil.copy2(builtin_templates() / "presentation" / "base.pptx", templates / "base.pptx")
    return project


def copy_fixture(project: Path) -> Path:
    folder = project / "workspace" / "presentation" / "phase12c"
    folder.mkdir(parents=True)
    shutil.copy2(FIXTURE, folder / "draft.md")
    return folder


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return deck_project(tmp_path_factory.mktemp("phase12c"))


@pytest.fixture(scope="module")
def built(project: Path) -> Path:
    folder = copy_fixture(project)
    result = runner.invoke(app, ["build", str(folder)])
    assert result.exit_code == 0, result.output
    return folder


def shape_named(slide, name: str):
    return next(shape for shape in slide.shapes if shape.name == name)


def shapes_named(slide, prefix: str):
    return [shape for shape in slide.shapes if shape.name.startswith(prefix)]


def slide_text(slide) -> str:
    return "\n".join(
        shape.text_frame.text
        for shape in slide.shapes
        if shape.has_text_frame and shape.text_frame.text.strip()
    )


# ---------------------------------------------------------------------------
# R10: sub-phases and the open-ended span
# ---------------------------------------------------------------------------


def test_subphases_parse_inside_the_parent():
    slide = parse_deck_slides(
        "<!-- layout: timeline -->\n# Plan\n"
        "- Assess | W1–3 | gate G1: depot list\n"
        "- Build | W3–9 | gate G3\n"
        "  - Dev | W3–5: three workers\n"
        "  - Test | W5–7 | gate G4: replay\n"
        "  - Prod | W7–9: one depot\n"
    )[0]
    build = slide.timeline_phases[1]
    assert build.details == []
    assert [(sub.name, sub.start, sub.end) for sub in build.subphases] == [
        ("Dev", 3, 5),
        ("Test", 5, 7),
        ("Prod", 7, 9),
    ]
    assert build.subphases[1].gate == "gate G4"
    assert timeline_card_lines(build) == [
        "**Dev**: three workers",
        "**Test** (gate G4): replay",
        "**Prod**: one depot",
    ]
    assert [segment.label for segment in timeline_bar_segments(build)] == [
        "Dev",
        "Test",
        "Prod",
    ]


def test_subphase_outside_its_parent_is_a_syntax_error_with_its_line():
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: timeline -->\n# Plan\n"
            "- Build | W4–8\n"
            "  - Test | W7–11: too late\n"
        )
    assert caught.value.line == 4
    assert "outside its parent" in str(caught.value)


def test_subphases_may_share_a_boundary_week_but_not_overlap():
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: timeline -->\n# Plan\n"
            "- Build | W4–10\n"
            "  - Dev | W4–7: too long\n"
            "  - Test | W6–8: starts inside Dev\n"
        )
    assert caught.value.line == 5
    assert "overlaps" in str(caught.value)


def test_shared_boundary_week_splits_at_its_midpoint():
    slide = parse_deck_slides(
        "<!-- layout: timeline -->\n# Plan\n"
        "- Build | W4–12\n"
        "  - Dev | W4–6\n"
        "  - Test | W6–8 | gate G4: replay\n"
        "  - Prod | W8–10\n"
        "  - Hypercare | W10–12\n"
    )[0]
    segments = timeline_bar_segments(slide.timeline_phases[0])
    assert [(segment.left, segment.right) for segment in segments] == [
        (4.0, 6.5),
        (6.5, 8.5),
        (8.5, 10.5),
        (10.5, 13.0),
    ]
    for previous, following in zip(segments, segments[1:], strict=False):
        assert previous.right <= following.left


def test_subphase_needs_the_parent_unit_and_a_numeric_span():
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: timeline -->\n# Plan\n"
            "- Build | W4–8\n"
            "  - Test | M2–3\n"
        )
    assert "same unit" in str(caught.value)
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: timeline -->\n# Plan\n- Build | W4–8\n  - Later | soon\n"
        )
    assert "numeric span" in str(caught.value)


@pytest.mark.parametrize(
    ("span", "start"),
    [("W13+", 13), ("after W12", 13), ("después de S12", 13)],
)
def test_open_ended_spans_have_no_end(span: str, start: int):
    slide = parse_deck_slides(
        f"<!-- layout: timeline -->\n# Plan\n- Build | W1–12\n- Optimize | {span}\n"
    )[0]
    phase = slide.timeline_phases[-1]
    assert phase.open_ended is True
    assert (phase.start, phase.end) == (start, None)
    assert slide.timeline_axis is not None
    assert slide.timeline_axis.open_ended is True
    # The numbered columns plus a wider trailing column for the open span.
    assert slide.timeline_axis.total_units == pytest.approx(13.8)
    assert slide.timeline_axis.open_width > 1.0
    assert timeline_bar_segments(phase)[0].open_ended is True


def test_only_the_last_phase_may_be_open_ended():
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: timeline -->\n# Plan\n- Optimize | W3+\n- Build | W4–8\n"
        )
    assert "only the last phase" in str(caught.value)


def test_open_ended_needs_a_numeric_axis():
    with pytest.raises(DeckSyntaxError) as caught:
        parse_deck_slides(
            "<!-- layout: timeline -->\n# Plan\n- Build | later\n- Optimize | W3+\n"
        )
    assert "numeric span" in str(caught.value)


def test_visible_texts_include_the_subphases():
    slide = parse_deck_slides(
        "<!-- layout: timeline -->\n# Plan\n"
        "- Build | W4–8 | gate G3\n  - Test | W5–7 | gate G4: replay of two days\n"
    )[0]
    texts = slide.visible_texts()
    assert "Test" in texts
    assert "W5–7" in texts
    assert "gate G4" in texts
    assert "replay of two days" in texts


# ---------------------------------------------------------------------------
# R10: rendering, full deck and condensed sheet
# ---------------------------------------------------------------------------


def test_full_timeline_draws_segments_and_an_open_bar(built: Path):
    prs = Presentation(str(built / "draft.pptx"))
    slide = prs.slides[TIMELINE_SLIDE]
    names = [shape.name for shape in slide.shapes]

    assert "Timeline bar 3" in names
    for position in (2, 3, 4):
        assert f"Timeline bar 3 segment {position}" in names
    assert "Timeline tick W13+" in names
    assert shape_named(slide, "Timeline tick W13+").text_frame.text == "W13+"

    # Dev, Test, Prod and Hypercare share their boundary weeks: the segments sit
    # side by side, in order, each with its own label inside its own stretch.
    segments = [
        shape_named(slide, name)
        for name in ("Timeline bar 3",) + tuple(
            f"Timeline bar 3 segment {position}" for position in (2, 3, 4)
        )
    ]
    for previous, following in zip(segments, segments[1:], strict=False):
        assert previous.left + previous.width <= following.left
    assert [shape.text_frame.text for shape in segments] == [
        "Dev",
        "Test",
        "Prod",
        "Hypercare",
    ]
    for shape in segments:
        for paragraph in shape.text_frame.paragraphs:
            for run in paragraph.runs:
                assert run.font.size >= Pt(MIN_BODY_PT - 1e-6)

    # The Build card carries the sub-phase names in bold, its gates and details.
    card = next(
        shape
        for shape in slide.shapes
        if shape.has_text_frame and "gate G4" in shape.text_frame.text
    )
    assert "Dev: three workers" in card.text_frame.text
    assert "Test (gate G4): replay of two peak days" in card.text_frame.text
    assert "Hypercare: on-call split" in card.text_frame.text
    assert any(
        run.font.bold for paragraph in card.text_frame.paragraphs for run in paragraph.runs
    )

    # The open-ended phase runs to the axis end on a dashed, muted bar, wide
    # enough for its span label. Its column is wider than a numbered week.
    open_bar = shape_named(slide, "Timeline bar 4")
    track = shape_named(slide, "Timeline track 4")
    plan = shape_named(slide, "Timeline bar 2")  # Plan, W3–5: three week columns
    assert open_bar.left + open_bar.width == track.left + track.width
    assert open_bar.line.dash_style is not None
    assert open_bar.text_frame.text == "W13+"
    assert open_bar.fill.fore_color.rgb != plan.fill.fore_color.rgb
    assert open_bar.width > (plan.width / 3) * 1.5


def test_condensed_sheet_keeps_groups_and_the_unit_chart(built: Path):
    prs = Presentation(str(built / "draft.condensed.pptx"))
    assert len(prs.slides) == 3  # title, one sheet, closing
    sheet = prs.slides[1]
    names = [shape.name for shape in sheet.shapes]
    assert "Timeline bar 3 segment 2" in names
    assert "Timeline tick W13+" in names
    assert "Diagram unit-1-1-1" in names
    assert "Diagram unit-2-5-4" in names


@pytest.mark.parametrize("artifact", ["draft.pptx", "draft.condensed.pptx"])
def test_deck_geometry_and_minimum_text_size(built: Path, artifact: str):
    prs = Presentation(str(built / artifact))
    width, height = prs.slide_width, prs.slide_height
    for index, slide in enumerate(prs.slides, start=1):
        for shape in slide.shapes:
            assert shape.left >= -Emu(2), (index, shape.name)
            assert shape.top >= -Emu(2), (index, shape.name)
            assert shape.left + shape.width <= width + Emu(2), (index, shape.name)
            assert shape.top + shape.height <= height + Emu(2), (index, shape.name)
            if not shape.has_text_frame:
                continue
            for paragraph in shape.text_frame.paragraphs:
                for run in paragraph.runs:
                    if run.font.size is None or not run.text.strip():
                        continue
                    assert run.font.size >= Pt(MIN_BODY_PT - 1e-6), (
                        index,
                        shape.name,
                        run.font.size,
                        run.text,
                    )


def test_units_diagram_sits_under_its_lead(built: Path):
    prs = Presentation(str(built / "draft.pptx"))
    slide = prs.slides[CUTOVER_SLIDE]
    squares = shapes_named(slide, "Diagram unit-")
    assert len(squares) == 20
    lead = next(
        shape
        for shape in slide.shapes
        if shape.has_text_frame and "Two clouds run in parallel" in shape.text_frame.text
    )
    assert lead.top + lead.height <= min(shape.top for shape in squares) + Emu(2)


def test_fixture_validates_without_errors(built: Path):
    result = runner.invoke(app, ["validate", str(built)])
    assert result.exit_code == 0, result.output
    assert "error" not in result.output.lower()
