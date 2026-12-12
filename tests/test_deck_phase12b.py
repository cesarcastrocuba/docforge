"""Decks phase 12, unit 12b: the step ribbon (R4) and its check."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt
from support import builtin_templates

from docforge.deck import DeckSyntaxError, parse_deck_slides
from docforge.renderers.base import DraftError, parse_draft_markdown
from docforge.renderers.deck_ribbon import (
    RIBBON_MIN_PT,
    active_steps,
    draw_step_ribbon,
    ribbon_height,
    ribbon_layout,
    ribbon_overflow,
    section_ribbon_width,
)
from docforge.renderers.pptx_renderer import (
    FontResolver,
    PptxRenderer,
    section_heading_region,
)
from docforge.validate.checker import DocumentValidator

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "decks" / "phase12-ribbon" / "draft.md"

STEPS = [
    "Clarify the question",
    "List the constraints",
    "Shape the options",
    "Prove the choice",
    "Plan the cutover",
    "Watch the move",
    "Review what changed",
]


def frontmatter(steps: list[str] | None = None, extra: str = "") -> str:
    lines = [
        "---",
        "title: 'Ribbon deck'",
        "doc_type: 'presentation'",
        "language: 'en'",
        "template: 'modern'",
        "date: '2026-11-29'",
    ]
    if steps is not None:
        lines.append("steps:")
        lines.extend(f'  - "{label}"' for label in steps)
    if extra:
        lines.append(extra)
    lines.append("---")
    return "\n".join(lines) + "\n\n"


def section_body(steps_line: str = "Steps: 1-3", subtitle: str = "What the part covers") -> str:
    return (
        "<!-- layout: section -->\n"
        "# 1 · Frame the move\n"
        f"{steps_line}\n"
        f"{subtitle}\n"
    )


@pytest.fixture
def deck_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolated DocForge project root with the built-in presentation template."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "workspace" / "presentation").mkdir(parents=True, exist_ok=True)
    (tmp_path / "templates" / "presentation").mkdir(parents=True, exist_ok=True)
    (tmp_path / "published").mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        builtin_templates() / "presentation" / "base.pptx",
        tmp_path / "templates" / "presentation" / "base.pptx",
    )
    return tmp_path


def write_deck(project: Path, slug: str, body: str, *, steps: list[str] | None = None) -> Path:
    folder = project / "workspace" / "presentation" / slug
    folder.mkdir(parents=True, exist_ok=True)
    draft = folder / "draft.md"
    draft.write_text(frontmatter(steps) + body, encoding="utf-8")
    return draft


@pytest.fixture(scope="module")
def ribbon_deck(tmp_path_factory: pytest.TempPathFactory) -> Presentation:
    """The phase 12 ribbon fixture, rendered with a seven-step ribbon."""
    project = tmp_path_factory.mktemp("phase12-ribbon")
    templates = project / "templates" / "presentation"
    templates.mkdir(parents=True)
    shutil.copy2(builtin_templates() / "presentation" / "base.pptx", templates / "base.pptx")
    folder = project / "workspace" / "presentation" / "ribbon"
    folder.mkdir(parents=True)
    draft = folder / "draft.md"
    shutil.copy2(FIXTURE, draft)
    out = folder / "draft.pptx"
    result = PptxRenderer().render(
        parse_draft_markdown(draft, root=project), out, project / "templates"
    )
    assert result.success, result.error_message
    return Presentation(str(out))


def ribbon_shapes(slide) -> dict[str, object]:
    return {
        shape.name: shape
        for shape in slide.shapes
        if shape.name.startswith("Step ribbon ")
    }


def section_slide_indexes(prs: Presentation) -> list[int]:
    """Slides whose body carries a ribbon, in deck order."""
    return [
        index
        for index, slide in enumerate(prs.slides)
        if ribbon_shapes(slide)
    ]


# ---------------------------------------------------------------------------
# R4 Parsing: the frontmatter field and the Steps: line
# ---------------------------------------------------------------------------


def test_frontmatter_steps_accepts_two_to_nine_labels(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        frontmatter(STEPS)
        + "<!-- layout: title -->\n# Ribbon deck\nFictitious example\n",
        encoding="utf-8",
    )

    ir = parse_draft_markdown(draft, root=tmp_path)

    assert ir.frontmatter.steps == STEPS


@pytest.mark.parametrize("count", [1, 10])
def test_frontmatter_steps_outside_two_to_nine_fails(tmp_path: Path, count: int):
    draft = tmp_path / "draft.md"
    draft.write_text(
        frontmatter([f"Step {index}" for index in range(1, count + 1)])
        + "<!-- layout: title -->\n# Ribbon deck\n",
        encoding="utf-8",
    )

    with pytest.raises(DraftError) as error:
        parse_draft_markdown(draft, root=tmp_path)

    assert "steps" in str(error.value)
    assert "2 to 9" in str(error.value)


def test_frontmatter_steps_rejects_an_empty_label(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        frontmatter(["One", "  ", "Three"]) + "<!-- layout: title -->\n# Ribbon deck\n",
        encoding="utf-8",
    )

    with pytest.raises(DraftError) as error:
        parse_draft_markdown(draft, root=tmp_path)

    assert "empty label" in str(error.value)


@pytest.mark.parametrize(
    ("steps_line", "expected"),
    [
        ("Steps: 1-3", {1, 2, 3}),
        ("Steps: 4, 5", {4, 5}),
        ("Steps: 2", {2}),
        ("Steps: 1–3", {1, 2, 3}),
        ("Pasos: 6,7", {6, 7}),
    ],
)
def test_steps_line_parses_ranges_and_lists(steps_line: str, expected: set[int]):
    slide = parse_deck_slides(section_body(steps_line))[0]

    assert slide.layout == "section"
    assert slide.steps_active == expected
    assert slide.steps_line == 3
    assert slide.subtitle == "What the part covers"


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("<!-- layout: section -->\n# 1 · Frame\nSteps:\n", "empty 'Steps:' value"),
        ("<!-- layout: section -->\n# 1 · Frame\nSteps: two\n", "cannot read 'two'"),
        ("<!-- layout: section -->\n# 1 · Frame\nSteps: 0\n", "must count up from 1"),
        ("<!-- layout: section -->\n# 1 · Frame\nSteps: 3-1\n", "must count up from 1"),
        ("<!-- layout: content -->\n# A content slide\nSteps: 1\n", "only valid on a 'section' slide"),
        (
            "<!-- layout: section -->\n# 1 · Frame\nSteps: 1\nSteps: 2\n",
            "duplicate 'Steps:' line",
        ),
    ],
)
def test_bad_steps_lines_raise_with_the_line(body: str, message: str):
    with pytest.raises(DeckSyntaxError) as error:
        parse_deck_slides(body)

    assert message in str(error.value)
    assert error.value.line >= 2
    assert "line " in str(error.value)


def test_a_steps_line_accepts_several_ranges():
    slide = parse_deck_slides(section_body("Steps: 1-2, 4, 6-7"))[0]

    assert slide.steps_active == {1, 2, 4, 6, 7}


def test_steps_outside_the_ribbon_fail_with_the_step_line():
    slide = parse_deck_slides(section_body("Steps: 1-9"))[0]

    with pytest.raises(DeckSyntaxError) as error:
        active_steps(STEPS, slide)

    assert "step 8" in str(error.value)
    assert "7 step(s)" in str(error.value)
    assert error.value.line == 3


# ---------------------------------------------------------------------------
# R4 Measuring: ribbon_height and ribbon_layout are pure
# ---------------------------------------------------------------------------


def test_ribbon_height_is_pure_and_reserves_two_lines(ribbon_deck: Presentation):
    width = section_ribbon_width(ribbon_deck, "1 · Frame the move")
    resolver = FontResolver(ribbon_deck)

    first = ribbon_height(STEPS, width, resolver)
    second = ribbon_height(STEPS, width, resolver)

    assert first == second > 0
    layout = ribbon_layout(STEPS, width, resolver)
    assert layout.fits
    assert layout.font_pt >= RIBBON_MIN_PT
    assert layout.height == first
    assert max(layout.lines) <= 2


def test_ribbon_height_grows_as_the_cells_narrow(ribbon_deck: Presentation):
    resolver = FontResolver(ribbon_deck)
    wide = section_ribbon_width(ribbon_deck, "1 · Frame the move")
    narrow = wide // 3

    assert ribbon_height(STEPS[:3], narrow, resolver) >= ribbon_height(
        STEPS[:3], wide, resolver
    )


def test_ribbon_overflow_explains_the_worst_label(ribbon_deck: Presentation):
    resolver = FontResolver(ribbon_deck)
    width = section_ribbon_width(ribbon_deck, "1 · Frame the move")
    long_steps = [
        "Clarify the question the depot manager actually asked",
        "List every constraint that survives a peak week",
        "Shape the options before anyone builds one",
        "Prove the choice under a real peak load",
        "Plan the cutover one depot at a time",
        "Watch the move with three numbers",
        "Review what changed after the peak",
        "Write the follow-up question",
        "Close the loop with the depots",
    ]

    assert ribbon_overflow(STEPS, width, resolver) is None
    detail = ribbon_overflow(long_steps, width, resolver)

    assert detail is not None
    assert "8 pt" in detail
    assert "maximum 2" in detail
    assert ribbon_layout(long_steps, width, resolver).font_pt == RIBBON_MIN_PT


def test_draw_returns_the_height_it_measured():
    prs = Presentation(str(builtin_templates() / "presentation" / "base.pptx"))
    resolver = FontResolver(prs)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    region_width = prs.slide_width // 2

    used = draw_step_ribbon(
        slide, (0, 0, region_width, prs.slide_height), STEPS, {2}, resolver
    )

    assert used == ribbon_height(STEPS, region_width, resolver)
    shapes = [shape for shape in slide.shapes if shape.name.startswith("Step ribbon ")]
    assert [shape.height for shape in shapes] == [used] * len(STEPS)
    assert [shape.left for shape in shapes] == sorted(shape.left for shape in shapes)
    assert all(a.left + a.width <= b.left for a, b in zip(shapes, shapes[1:], strict=False))


# ---------------------------------------------------------------------------
# R4 Rendering: the ribbon on the full deck's section slide
# ---------------------------------------------------------------------------


def test_every_section_slide_carries_the_seven_step_ribbon(ribbon_deck: Presentation):
    sections = section_slide_indexes(ribbon_deck)

    assert sections == [1, 4, 7]
    for index in sections:
        slide = ribbon_deck.slides[index]
        shapes = ribbon_shapes(slide)
        assert list(shapes) == [f"Step ribbon {number}" for number in range(1, 8)]
        texts = [shapes[name].text_frame.text for name in shapes]
        assert "1  Clarify the question" in texts[0]
        assert "7  Review what changed" in texts[6]


def test_the_ribbon_sits_under_the_subtitle_and_inside_the_slide(ribbon_deck: Presentation):
    for index in section_slide_indexes(ribbon_deck):
        slide = ribbon_deck.slides[index]
        sub = {shape.name: shape for shape in slide.shapes}["Section subtitle"]
        shapes = list(ribbon_shapes(slide).values())
        assert shapes[0].top > sub.top + sub.height
        assert shapes[0].left >= 0
        last = shapes[-1]
        assert last.left + last.width <= ribbon_deck.slide_width
        assert last.top + last.height <= ribbon_deck.slide_height


def test_covered_steps_use_the_accent_fill_and_the_rest_a_light_outline(ribbon_deck: Presentation):
    from docforge.design import current_tokens

    tokens = current_tokens()
    accent = tokens.color_value("accent").lstrip("#").upper()
    surface = tokens.color_value("surface").lstrip("#").upper()
    border = tokens.color_value("border").lstrip("#").upper()
    covered = {1: {1, 2, 3}, 4: {4, 5}, 7: {6, 7}}

    for index, active in covered.items():
        shapes = ribbon_shapes(ribbon_deck.slides[index])
        for number in range(1, 8):
            shape = shapes[f"Step ribbon {number}"]
            assert shape.auto_shape_type == MSO_SHAPE.ROUNDED_RECTANGLE
            if number in active:
                assert str(shape.fill.fore_color.rgb) == accent
            else:
                assert str(shape.fill.fore_color.rgb) == surface
                assert str(shape.line.color.rgb) == border
                assert shape.line.width >= Pt(0.5)
            # The number is bold in both states, so the sequence stays scannable.
            assert shape.text_frame.paragraphs[0].runs[0].font.bold is True


def test_the_ribbon_sits_about_a_fifth_of_an_inch_below_the_subtitle(ribbon_deck: Presentation):
    for index in section_slide_indexes(ribbon_deck):
        slide = ribbon_deck.slides[index]
        sub = {shape.name: shape for shape in slide.shapes}["Section subtitle"]
        first = list(ribbon_shapes(slide).values())[0]

        gap = first.top - (sub.top + sub.height)

        assert gap == int(Inches(0.18)), gap


def test_ribbon_text_stays_above_eight_points_and_two_lines(ribbon_deck: Presentation):
    resolver = FontResolver(ribbon_deck)
    slide = ribbon_deck.slides[1]
    title = "1 · Frame the move"

    for shape in ribbon_shapes(slide).values():
        runs = shape.text_frame.paragraphs[0].runs
        size = runs[0].font.size.pt
        assert size >= RIBBON_MIN_PT
        assert all(run.font.size.pt == size for run in runs)
        layout = ribbon_layout(STEPS, section_heading_region(ribbon_deck, title)[1], resolver)
        assert layout.font_pt == size
        assert max(layout.lines) <= 2
        # Two lines of text plus padding still fit the box that was drawn.
        assert shape.height >= 2 * size * 1.25 * 12700


def test_ribbon_measures_at_the_size_it_draws_with_a_brand_scale(tmp_path: Path):
    import json

    from docforge.design import load_tokens, using_tokens
    from docforge.renderers.deck_ribbon import (
        RIBBON_COMPACT_GAP,
        _text_width_pt,
        ribbon_cell_width,
        ribbon_display_text,
    )
    from docforge.renderers.pptx_renderer import measured_lines

    brand = tmp_path / "brand.json"
    brand.write_text(json.dumps({"type": {"body_size_pt": 12}}), encoding="utf-8")
    labels = [
        "Clarify the question",
        "List the constraints",
        "Shape the options",
        "Prove the choice",
        "Plan the cutover",
        "Watch the move",
        "Review the change",
    ]
    # At this width the labels fit on two lines at the drawn 10 pt but need a
    # third line if the brand scale is applied to the measurement.
    width = 6_200_000
    prs = Presentation(str(builtin_templates() / "presentation" / "base.pptx"))
    resolver = FontResolver(prs)
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    with using_tokens(load_tokens(brand)):
        used = draw_step_ribbon(
            slide, (0, 0, width, prs.slide_height), labels, {1}, resolver
        )
        layout = ribbon_layout(labels, width, resolver)

    assert layout.font_pt == 10.0
    shapes = [shape for shape in slide.shapes if shape.name.startswith("Step ribbon ")]
    drawn = {
        run.font.size.pt
        for shape in shapes
        for paragraph in shape.text_frame.paragraphs
        for run in paragraph.runs
        if run.text.strip()
    }
    assert all(abs(size - layout.font_pt) < 0.02 for size in drawn)
    cell_width = ribbon_cell_width(width, len(labels), RIBBON_COMPACT_GAP)
    recomputed = tuple(
        measured_lines(
            ribbon_display_text(index + 1, label),
            _text_width_pt(cell_width),
            layout.font_pt,
            resolver,
        )
        for index, label in enumerate(labels)
    )
    assert recomputed == layout.lines
    assert used == layout.height


def test_a_deck_without_steps_draws_no_ribbon(deck_project: Path):
    body = section_body("Steps: 1-2") + "\n---\n\n<!-- layout: closing -->\n# Questions\n"
    draft = write_deck(deck_project, "no-steps", body, steps=None)
    out = draft.parent / "draft.pptx"

    result = PptxRenderer().render(
        parse_draft_markdown(draft, root=deck_project), out, deck_project / "templates"
    )

    assert result.success, result.error_message
    prs = Presentation(str(out))
    assert section_slide_indexes(prs) == []
    titles = [shape.name for shape in prs.slides[0].shapes]
    assert "Section subtitle" in titles  # the Steps: line never becomes body text


def test_a_steps_line_never_becomes_slide_text(ribbon_deck: Presentation):
    slide = ribbon_deck.slides[1]
    texts = [
        shape.text_frame.text
        for shape in slide.shapes
        if shape.has_text_frame and shape.text_frame.text.strip()
    ]

    assert not any(text.startswith("Steps:") for text in texts)


# ---------------------------------------------------------------------------
# R4 Validation: the ribbon is measured by the check as well
# ---------------------------------------------------------------------------


def test_validate_reports_a_ribbon_that_cannot_fit(deck_project: Path):
    long_steps = [
        "Clarify the question the depot manager actually asked",
        "List every constraint that survives a peak week",
        "Shape the options before anyone builds one",
        "Prove the choice under a real peak load",
        "Plan the cutover one depot at a time",
        "Watch the move with three numbers",
        "Review what changed after the peak",
        "Write the follow-up question",
        "Close the loop with the depots",
    ]
    draft = write_deck(
        deck_project, "long-ribbon", section_body("Steps: 1-3"), steps=long_steps
    )

    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False, root=deck_project
    )

    overflow = [issue for issue in report.issues if issue.rule == "deck_text_overflow"]
    assert overflow, [issue.message for issue in report.issues]
    assert "step ribbon" in overflow[0].message
    assert "8 pt" in overflow[0].message


def test_validate_reports_an_out_of_range_step(deck_project: Path):
    draft = write_deck(
        deck_project, "step-range", section_body("Steps: 1-9"), steps=STEPS
    )

    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False, root=deck_project
    )

    problems = [issue for issue in report.issues if issue.rule == "deck_steps"]
    assert problems, [issue.message for issue in report.issues]
    assert "step 8" in problems[0].message
    assert problems[0].level == "error"


def test_validate_warns_when_steps_have_no_ribbon(deck_project: Path):
    draft = write_deck(
        deck_project, "steps-no-list", section_body("Steps: 1-2"), steps=None
    )

    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False, root=deck_project
    )

    warnings = [
        issue for issue in report.issues if issue.rule == "deck_steps_without_ribbon"
    ]
    assert warnings, [issue.message for issue in report.issues]
    assert warnings[0].level == "warning"


def test_the_fixture_validates_without_steps_problems(deck_project: Path):
    folder = deck_project / "workspace" / "presentation" / "ribbon"
    folder.mkdir(parents=True)
    draft = folder / "draft.md"
    shutil.copy2(FIXTURE, draft)

    report = DocumentValidator().validate_package(
        draft, output_dir=folder, generate_previews=False, root=deck_project
    )

    errors = [
        issue
        for issue in report.issues
        if issue.level == "error"
        and issue.rule in ("deck_steps", "deck_text_overflow")
    ]
    assert not errors, [issue.message for issue in errors]
