"""Tests for Decks Phase 11 unit 11b (R3, R6, R7)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.util import Inches
from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app
from docforge.ingest.engine import ingest_domain
from docforge.ingest.extractors import extract_to_markdown
from docforge.validate.checker import DocumentValidator

runner = CliRunner()


@pytest.fixture
def deck_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolated DocForge project root with the built-in presentation template."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "workspace" / "presentation").mkdir(parents=True, exist_ok=True)
    (tmp_path / "templates" / "presentation").mkdir(parents=True, exist_ok=True)
    (tmp_path / "published").mkdir(parents=True, exist_ok=True)
    base_src = builtin_templates() / "presentation" / "base.pptx"
    shutil.copy2(base_src, tmp_path / "templates" / "presentation" / "base.pptx")
    return tmp_path


def _build_sample_material_pptx(path: Path) -> Path:
    """Build an invented two-slide .pptx with out-of-order boxes, groups, a table, and notes."""
    prs = Presentation()

    # Slide 1: title, out-of-order text boxes, grouped shapes, and speaker notes
    slide1 = prs.slides.add_slide(prs.slide_layouts[5])  # Title Only
    slide1.shapes.title.text = "Parcel Pipeline Baseline"

    lower = slide1.shapes.add_textbox(Inches(1.0), Inches(4.2), Inches(6.0), Inches(0.8))
    lower.text_frame.text = "Bottom takeaway: 99.95% delivery in November 2025"

    upper = slide1.shapes.add_textbox(Inches(1.0), Inches(1.6), Inches(6.0), Inches(0.8))
    upper.text_frame.text = "Top summary: 42 depots active"

    group = slide1.shapes.add_group_shape()
    right_box = group.shapes.add_textbox(Inches(5.5), Inches(2.8), Inches(3.0), Inches(0.8))
    right_box.text_frame.text = "Grouped right: 15 ms p95"
    left_box = group.shapes.add_textbox(Inches(1.0), Inches(2.8), Inches(3.0), Inches(0.8))
    left_box.text_frame.text = "Grouped left: 1200 scans/s"

    slide1.notes_slide.notes_text_frame.text = "Confirm 42 depots with regional ops."

    # Slide 2: title, Markdown-escaped table, and speaker notes
    slide2 = prs.slides.add_slide(prs.slide_layouts[5])
    slide2.shapes.title.text = "Throughput Matrix"

    table_shape = slide2.shapes.add_table(3, 2, Inches(1.0), Inches(1.8), Inches(6.0), Inches(1.8))
    rows = [
        ["Stage", "Peak rate"],
        ["Ingest | Edge", "8500"],
        ["Route matcher", "8200"],
    ]
    for r_idx, row in enumerate(rows):
        for c_idx, val in enumerate(row):
            table_shape.table.cell(r_idx, c_idx).text = val

    slide2.notes_slide.notes_text_frame.text = "Measured during peak replay."

    prs.save(str(path))
    return path


# ---------------------------------------------------------------------------
# R6: Built-in .pptx extractor usable as deck material and ingest source
# ---------------------------------------------------------------------------


def test_pptx_extractor_formats_slides_groups_tables_and_notes_deterministically(
    tmp_path: Path,
) -> None:
    pptx_path = _build_sample_material_pptx(tmp_path / "previous.pptx")

    first = extract_to_markdown(pptx_path)
    second = extract_to_markdown(pptx_path)
    assert first == second

    assert "## Slide 1: Parcel Pipeline Baseline" in first
    assert "## Slide 2: Throughput Matrix" in first
    # Title text appears once in the Slide 1 heading, not duplicated as a body block
    assert first.count("Parcel Pipeline Baseline") == 1

    # Reading order: top-to-bottom, left-to-right (including grouped shapes), then Notes:
    s1_section = first.split("## Slide 2:")[0]
    idx_top = s1_section.index("Top summary: 42 depots active")
    idx_left = s1_section.index("Grouped left: 1200 scans/s")
    idx_right = s1_section.index("Grouped right: 15 ms p95")
    idx_bottom = s1_section.index("Bottom takeaway: 99.95% delivery in November 2025")
    idx_notes = s1_section.index("Notes:\nConfirm 42 depots with regional ops.")
    assert idx_top < idx_left < idx_right < idx_bottom < idx_notes

    # Slide 2 table rendered as GFM table with escaped pipe, followed by Notes:
    s2_section = "## Slide 2:" + first.split("## Slide 2:")[1]
    assert "| Stage | Peak rate |" in s2_section
    assert "| --- | --- |" in s2_section
    assert r"| Ingest \| Edge | 8500 |" in s2_section
    assert "| Route matcher | 8200 |" in s2_section
    assert s2_section.index("| Route matcher | 8200 |") < s2_section.index(
        "Notes:\nMeasured during peak replay."
    )


def test_deck_from_pptx_and_ingest_feed_evidence_checks(deck_project: Path) -> None:
    old_pptx = _build_sample_material_pptx(deck_project / "old_review.pptx")

    # 1. docforge deck --from old_review.pptx extracts material/old_review.md
    res = runner.invoke(
        app,
        ["deck", "followup", "--topic", "Pipeline Follow-up", "--from", str(old_pptx)],
    )
    assert res.exit_code == 0, res.output

    deck_dir = deck_project / "workspace" / "presentation" / "followup"
    material_md = deck_dir / "material" / "old_review.md"
    assert material_md.is_file()
    assert "## Slide 1: Parcel Pipeline Baseline" in material_md.read_text(encoding="utf-8")

    # Facts from text frames, grouped shapes, tables, and notes vouch for draft claims
    valid_draft = (
        "---\n"
        "title: 'Pipeline Follow-up'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "---\n\n"
        "<!-- layout: content -->\n"
        "# Baseline carried forward\n"
        "- Active across 42 depots handling 1200 scans/s at 15 ms p95\n"
        "- Peak ingest reached 8500 with 99.95% delivery in November 2025\n"
    )
    (deck_dir / "draft.md").write_text(valid_draft, encoding="utf-8")
    report_ok = DocumentValidator().validate_package(
        deck_dir / "draft.md", generate_previews=False, root=deck_project
    )
    evidence_errors = [
        i
        for i in report_ok.issues
        if i.rule in ("deck_unsupported_figure", "deck_unsupported_date")
    ]
    assert not evidence_errors, evidence_errors

    # Unverified figure still triggers deck_unsupported_figure
    (deck_dir / "draft.md").write_text(
        valid_draft + "- Unverified target of 99999 depots\n", encoding="utf-8"
    )
    report_bad = DocumentValidator().validate_package(
        deck_dir / "draft.md", generate_previews=False, root=deck_project
    )
    assert any(
        i.rule == "deck_unsupported_figure" and "99999" in i.message
        for i in report_bad.issues
    )

    # 2. docforge ingest accepts .pptx in resources/<domain>/raw/
    raw_dir = deck_project / "resources" / "curriculum" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(old_pptx, raw_dir / "old_review.pptx")

    manifest = ingest_domain("curriculum", base_dir=deck_project)
    assert len(manifest.sources) == 1
    assert manifest.sources[0].source_format == "pptx"
    norm_path = deck_project / manifest.sources[0].normalized_md_path
    assert norm_path.is_file()
    assert "## Slide 2: Throughput Matrix" in norm_path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# R7: Short lead above table/chart/diagram, otherwise deck_content_dropped
# ---------------------------------------------------------------------------


def test_content_short_lead_renders_above_table_chart_and_diagram(
    deck_project: Path,
) -> None:
    from docforge.renderers.base import parse_draft_markdown
    from docforge.renderers.pptx_renderer import PptxRenderer

    body = (
        "<!-- layout: content -->\n"
        "# Load test criteria\n\n"
        "Same replay, same stream, two runtimes: the new one must match the old.\n\n"
        "| Measure | Criterion |\n"
        "| :--- | :--- |\n"
        "| Latency p95 | Within 10% |\n"
        "| Duplicate scans | Zero |\n\n"
        "Source: Replay plan\n"
        "\n---\n\n"
        "<!-- layout: content -->\n"
        "# Throughput by wave\n\n"
        "- Wave one moves scan ingest\n"
        "- Wave two moves route matcher\n"
        "- Wave three moves notifier\n\n"
        "<!-- chart: column -->\n"
        "| Wave | Scans |\n"
        "| :--- | ---: |\n"
        "| W1 | 1200 |\n"
        "| W2 | 2400 |\n\n"
        "Source: Replay plan\n"
        "\n---\n\n"
        "<!-- layout: content -->\n"
        "# Minimal topology\n\n"
        "- Depots push batches to ingest\n"
        "- Stream stays in place\n\n"
        "```diagram\n"
        "type: c4-context\n"
        "legend: none\n"
        "elements:\n"
        "  - {id: depots, kind: system, external: true, label: Depots, description: Scanners}\n"
        "  - {id: ingest, kind: system, label: Ingest, description: Worker}\n"
        "relations:\n"
        "  - {from: depots, to: ingest, label: Sends batches}\n"
        "```\n"
    )
    deck_dir = deck_project / "workspace" / "presentation" / "lead-ok"
    deck_dir.mkdir(parents=True, exist_ok=True)
    draft = deck_dir / "draft.md"
    draft.write_text(
        "---\n"
        "title: 'Lead Deck'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "---\n\n"
        + body,
        encoding="utf-8",
    )

    ir = parse_draft_markdown(draft, root=deck_project)
    out = deck_dir / "draft.pptx"
    rendered = PptxRenderer().render(ir, out, deck_project / "templates")
    assert rendered.success, rendered.error_message

    prs = Presentation(str(out))
    assert len(prs.slides) == 3

    # Slide 1: lead paragraph above table
    s0 = prs.slides[0]
    lead0 = next((sh for sh in s0.shapes if sh.name == "Content lead"), None)
    assert lead0 is not None
    assert "Same replay, same stream" in lead0.text_frame.text
    tbl0 = next(sh for sh in s0.shapes if sh.has_table)
    assert lead0.top + lead0.height <= tbl0.top

    # Slide 2: 3 lead bullets above chart
    s1 = prs.slides[1]
    lead1 = next((sh for sh in s1.shapes if sh.name == "Content lead"), None)
    assert lead1 is not None
    assert "Wave three moves notifier" in lead1.text_frame.text
    chart1 = next(sh for sh in s1.shapes if sh.has_chart)
    assert lead1.top + lead1.height <= chart1.top

    # Slide 3: 2 lead bullets above diagram shapes
    s2 = prs.slides[2]
    lead2 = next((sh for sh in s2.shapes if sh.name == "Content lead"), None)
    assert lead2 is not None
    assert "Stream stays in place" in lead2.text_frame.text
    diag_shapes = [sh for sh in s2.shapes if sh.name.startswith("Diagram ")]
    assert diag_shapes
    assert lead2.top + lead2.height <= min(sh.top for sh in diag_shapes)

    # Validation succeeds without errors
    build_res = runner.invoke(app, ["build", str(deck_dir)])
    assert build_res.exit_code == 0, build_res.output
    report = DocumentValidator().validate_package(
        draft, output_dir=deck_dir, generate_previews=False, root=deck_project
    )
    errors = [i for i in report.issues if i.level == "error"]
    assert not errors, errors


@pytest.mark.parametrize(
    ("slug", "body", "expected_snippet"),
    [
        (
            "drop-four-bullets-table",
            "<!-- layout: content -->\n# Too many bullets\n"
            "- One\n- Two\n- Three\n- Four\n\n"
            "| A | B |\n| :--- | :--- |\n| x | y |\n",
            "4 bullets",
        ),
        (
            "drop-two-paras-table",
            "<!-- layout: content -->\n# Two paragraphs\n"
            "First paragraph.\n\nSecond paragraph.\n\n"
            "| A | B |\n| :--- | :--- |\n| x | y |\n",
            "2 paragraphs",
        ),
        (
            "drop-mixed-chart",
            "<!-- layout: content -->\n# Mixed lead\n"
            "Intro paragraph.\n- Extra bullet\n\n"
            "<!-- chart: bar -->\n"
            "| A | B |\n| :--- | ---: |\n| x | 10 |\n\nSource: Plan\n",
            "paragraph",
        ),
        (
            "drop-four-bullets-diagram",
            "<!-- layout: content -->\n# Diagram with four bullets\n"
            "- One\n- Two\n- Three\n- Four\n\n"
            "```diagram\n"
            "type: c4-context\n"
            "elements:\n"
            "  - {id: a, kind: system, label: Alpha}\n"
            "```\n",
            "4 bullets",
        ),
    ],
)
def test_content_excess_or_trailing_text_reports_deck_content_dropped(
    deck_project: Path, slug: str, body: str, expected_snippet: str
) -> None:
    deck_dir = deck_project / "workspace" / "presentation" / slug
    deck_dir.mkdir(parents=True, exist_ok=True)
    draft = deck_dir / "draft.md"
    draft.write_text(
        "---\n"
        "title: 'Dropped Content'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "---\n\n"
        + body,
        encoding="utf-8",
    )
    report = DocumentValidator().validate_package(
        draft, output_dir=deck_dir, generate_previews=False, root=deck_project
    )
    dropped = [i for i in report.issues if i.rule == "deck_content_dropped"]
    assert dropped, report.issues
    assert dropped[0].level == "error"
    msg = dropped[0].message.lower()
    assert "slide 1" in msg
    assert expected_snippet.lower() in msg
    assert "note" in msg and "slide" in msg


@pytest.mark.parametrize(
    ("slug", "figure"),
    [
        (
            "trailing-table",
            "<!-- layout: content -->\n# A table and its rules\n"
            "| A | B |\n| :--- | :--- |\n| x | y |\n\n"
            "- One rule under the table\n",
        ),
        (
            "trailing-diagram",
            "<!-- layout: content -->\n# A diagram and its rules\n"
            "```diagram\n"
            "type: c4-context\n"
            "elements:\n"
            "  - {id: a, kind: system, label: Alpha}\n"
            "```\n\n"
            "- One rule under the diagram\n",
        ),
    ],
)
def test_content_trailing_text_is_drawn_under_the_figure(
    deck_project: Path, slug: str, figure: str
) -> None:
    deck_dir = deck_project / "workspace" / "presentation" / slug
    deck_dir.mkdir(parents=True, exist_ok=True)
    draft = deck_dir / "draft.md"
    draft.write_text(
        "---\n"
        "title: 'Trailing Text'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "---\n\n"
        + figure,
        encoding="utf-8",
    )
    report = DocumentValidator().validate_package(
        draft, output_dir=deck_dir, generate_previews=False, root=deck_project
    )
    dropped = [i for i in report.issues if i.rule == "deck_content_dropped"]
    assert not dropped, dropped

    result = runner.invoke(app, ["build", str(deck_dir)])
    assert result.exit_code == 0, result.output
    prs = Presentation(str(deck_dir / "draft.pptx"))
    slide = prs.slides[0]
    trailing = next(shape for shape in slide.shapes if shape.name == "Content trailing")
    assert "One rule under" in trailing.text_frame.text
    figure_bottom = max(
        shape.top + shape.height
        for shape in slide.shapes
        if shape.name.startswith("Diagram") or getattr(shape, "has_table", False)
    )
    assert trailing.top >= figure_bottom


def test_phase11_fixture_copy_with_too_much_text_before_table_fails_r7(
    deck_project: Path,
) -> None:
    import re

    fixture_path = Path(__file__).resolve().parent / "fixtures" / "decks" / "phase11" / "draft.md"
    raw = re.sub(r'\{\.highlight badge="[^"]*"\}', "{.highlight}", fixture_path.read_text(encoding="utf-8"))
    target = "Same replay, same stream, two runtimes: the new one must match the old within the agreed margin."
    assert target in raw
    overloaded = raw.replace(
        target,
        "- First replay check on scan ingest\n"
        "- Second replay check on route matcher\n"
        "- Third replay check on notifier\n"
        "- Fourth replay check on carrier gateway",
    )
    deck_dir = deck_project / "workspace" / "presentation" / "phase11-r7-fail"
    deck_dir.mkdir(parents=True, exist_ok=True)
    draft = deck_dir / "draft.md"
    draft.write_text(overloaded, encoding="utf-8")

    report = DocumentValidator().validate_package(
        draft, output_dir=deck_dir, generate_previews=False, root=deck_project
    )
    dropped = [i for i in report.issues if i.rule == "deck_content_dropped"]
    assert dropped, report.issues
    assert "Slide 8" in dropped[0].message


# ---------------------------------------------------------------------------
# R3: Slide-region diagram layout, orientation ignored, deck_diagram_small
# ---------------------------------------------------------------------------


def test_phase11_deployment_diagram_fits_slide_without_orientation_at_1_5x_text(
    deck_project: Path,
) -> None:
    import re

    from diagramforge import build_scene, parse_diagram
    from diagramforge.pptx import draw_scene_on_slide, fit_scale, scene_min_font_size

    from docforge.profiles import get_profile
    from docforge.renderers.base import parse_draft_markdown
    from docforge.renderers.pptx_renderer import (
        PptxRenderer,
        body_region,
        content_placeholders,
        find_layout,
        is_picture_placeholder,
        open_base_presentation,
        region_size_pt,
    )

    def _min_rendered_run_pt(pptx_slide) -> float:
        sizes = [
            run.font.size.pt
            for shape in pptx_slide.shapes
            if shape.has_text_frame
            and (shape.name.startswith("Diagram ") or shape.name == "Diagram key")
            for para in shape.text_frame.paragraphs
            for run in para.runs
            if run.text.strip() and run.font.size is not None
        ]
        assert sizes
        return min(sizes)

    fixture_path = Path(__file__).resolve().parent / "fixtures" / "decks" / "phase11" / "draft.md"
    raw = re.sub(
        r'\{\.highlight badge="[^"]*"\}',
        "{.highlight}",
        fixture_path.read_text(encoding="utf-8"),
    )
    deck_dir = deck_project / "workspace" / "presentation" / "phase11-r3"
    deck_dir.mkdir(parents=True, exist_ok=True)
    draft = deck_dir / "draft.md"
    draft.write_text(raw, encoding="utf-8")

    # Measure baseline page layout fitted into the slide's body region (both scene & rendered runs)
    profile = get_profile("presentation", deck_project)
    base_prs = open_base_presentation(profile, deck_project)
    layout = find_layout(base_prs, "content")
    boxes = [p for p in content_placeholders(layout) if not is_picture_placeholder(p)]
    region_emu = body_region(base_prs, boxes[0] if boxes else None)

    diag_yaml = raw.split("```diagram\n", 1)[1].split("```", 1)[0]
    assert "orientation" not in diag_yaml
    parsed_diag = parse_diagram(diag_yaml)
    page_scene = build_scene(parsed_diag, caption=False)
    page_label_pt = scene_min_font_size(page_scene) * fit_scale(page_scene, region_emu)
    page_slide = base_prs.slides.add_slide(layout)
    draw_scene_on_slide(page_slide, page_scene, region_emu)
    page_smallest_pt = _min_rendered_run_pt(page_slide)

    # Build and validate the deck
    build_res = runner.invoke(app, ["build", str(deck_dir)])
    assert build_res.exit_code == 0, build_res.output
    report = DocumentValidator().validate_package(
        draft, output_dir=deck_dir, generate_previews=False, root=deck_project
    )
    errors = [i for i in report.issues if i.level == "error"]
    assert not errors, errors

    # Measure actual rendered diagram font sizes on Slide 9 (index 8) and scene label metric
    slide_scene = build_scene(parsed_diag, caption=False, region=region_size_pt(region_emu))
    slide_label_pt = scene_min_font_size(slide_scene) * fit_scale(slide_scene, region_emu)
    assert slide_label_pt >= 1.5 * page_label_pt

    built_prs = Presentation(str(deck_dir / "draft.pptx"))
    slide_smallest_pt = _min_rendered_run_pt(built_prs.slides[8])
    assert slide_smallest_pt >= 1.5 * page_smallest_pt, (
        f"Expected slide smallest text >= 1.5x page layout ({1.5 * page_smallest_pt:.2f} pt), "
        f"got {slide_smallest_pt:.2f} pt (page was {page_smallest_pt:.2f} pt)"
    )

    # Explicit orientation: portrait is ignored on slides
    portrait_md = (
        "---\n"
        "title: 'Orientation Ignored'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "---\n\n"
        "<!-- layout: content -->\n"
        "# Deployment\n\n"
        "```diagram\n"
        "orientation: portrait\n"
        + diag_yaml
        + "```\n"
    )
    p_dir = deck_project / "workspace" / "presentation" / "portrait-ignored"
    p_dir.mkdir(parents=True, exist_ok=True)
    p_draft = p_dir / "draft.md"
    p_draft.write_text(portrait_md, encoding="utf-8")
    p_out = p_dir / "draft.pptx"
    assert PptxRenderer().render(
        parse_draft_markdown(p_draft, root=deck_project), p_out, deck_project / "templates"
    ).success
    p_prs = Presentation(str(p_out))
    assert _min_rendered_run_pt(p_prs.slides[0]) == pytest.approx(slide_smallest_pt, abs=0.05)


def test_slide_region_wraps_deployment_cloud_and_auto_c4_to_aspect_ratio() -> None:
    from diagramforge import build_scene, parse_diagram

    wide_region = (864.0, 356.4)
    tall_region = (340.0, 720.0)

    # 1. Auto C4 chain without explicit direction: wide on wide region, tall on tall region
    c4_chain = parse_diagram(
        "type: c4-container\n"
        "legend: none\n"
        "elements:\n"
        "  - {id: a, kind: container, label: Edge, technology: Go}\n"
        "  - {id: b, kind: container, label: Ingest, technology: Go}\n"
        "  - {id: c, kind: container, label: Matcher, technology: Go}\n"
        "  - {id: d, kind: database, label: Store, technology: Postgres}\n"
        "relations:\n"
        "  - {from: a, to: b, label: Forwards, technology: gRPC}\n"
        "  - {from: b, to: c, label: Streams, technology: Kafka}\n"
        "  - {from: c, to: d, label: Writes, technology: SQL}\n"
    )
    c4_wide = build_scene(c4_chain, caption=False, region=wide_region)
    c4_tall = build_scene(c4_chain, caption=False, region=tall_region)
    assert c4_wide.width > c4_wide.height
    assert c4_tall.height > c4_tall.width

    # 2. Cloud cells with many sibling elements wrap to match slide region aspect ratio
    cloud_siblings = parse_diagram(
        "type: c4-container\n"
        "style: cloud\n"
        "legend: none\n"
        "elements:\n"
        + "".join(
            f"  - {{id: s{i}, kind: container, label: Worker {i}, technology: Container}}\n"
            for i in range(1, 9)
        )
    )
    cloud_page = build_scene(cloud_siblings, caption=False)
    cloud_slide = build_scene(cloud_siblings, caption=False, region=wide_region)
    assert cloud_slide.width > cloud_slide.height
    slide_fit = min(wide_region[0] / cloud_slide.width, wide_region[1] / cloud_slide.height)
    page_fit = min(wide_region[0] / cloud_page.width, wide_region[1] / cloud_page.height)
    assert slide_fit > page_fit

    # 3. Deployment roots wrap wide on a wide region and tall on a tall region
    deploy = parse_diagram(
        "type: deployment\n"
        "legend: none\n"
        "nodes:\n"
        "  - {id: n1, label: Node 1, contains: [e1, e2]}\n"
        "  - {id: n2, label: Node 2, contains: [e3, e4]}\n"
        "  - {id: n3, label: Node 3, contains: [e5]}\n"
        "  - {id: n4, label: Node 4, contains: [e6]}\n"
        "elements:\n"
        + "".join(
            f"  - {{id: e{i}, kind: container, label: App {i}, technology: Docker}}\n"
            for i in range(1, 7)
        )
    )
    dep_wide = build_scene(deploy, caption=False, region=wide_region)
    dep_tall = build_scene(deploy, caption=False, region=tall_region)
    assert dep_wide.width > dep_wide.height
    assert dep_tall.height > dep_tall.width


def test_deck_diagram_small_warning_names_size_slide_and_concrete_fix(
    deck_project: Path,
) -> None:
    import re

    body = (
        "<!-- layout: content -->\n"
        "# Dense grid\n\n"
        "```diagram\n"
        "type: c4-context\n"
        "elements:\n"
        + "".join(
            f"  - {{id: e{c}, kind: system, label: System {c}, description: Role {c}, at: [0, {c}]}}\n"
            for c in range(7)
        )
        + "```\n"
    )
    deck_dir = deck_project / "workspace" / "presentation" / "small-diag"
    deck_dir.mkdir(parents=True, exist_ok=True)
    draft = deck_dir / "draft.md"
    draft.write_text(
        "---\n"
        "title: 'Small Diagram'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "---\n\n"
        + body,
        encoding="utf-8",
    )
    report = DocumentValidator().validate_package(
        draft, output_dir=deck_dir, generate_previews=False, root=deck_project
    )
    warnings = [i for i in report.issues if i.rule == "deck_diagram_small"]
    assert len(warnings) == 1
    w = warnings[0]
    assert w.level == "warning"
    assert "Slide 1" in w.message
    assert re.search(r"\d+\.\d+ pt", w.message)
    assert "fewer elements" in w.message.lower()
    assert "two slides" in w.message.lower()
    assert "fewer columns" not in w.message.lower()


# ---------------------------------------------------------------------------
# Review 1 fixes (items 1–6)
# ---------------------------------------------------------------------------


def test_review1_slide_region_never_below_landscape_page_layout() -> None:
    import re

    from diagramforge import (
        build_scene,
        check_diagram,
        find_diagram_blocks,
        parse_diagram,
    )
    from diagramforge.layout import scene_min_font_size

    region = (864.0, 356.0)
    fixtures_root = Path(__file__).resolve().parent / "fixtures"

    sources: list[tuple[str, str]] = []
    for name in ("two-roots.md", "network.md"):
        md_text = (fixtures_root / "diagrams" / "phase10f" / name).read_text(encoding="utf-8")
        for idx, block in enumerate(find_diagram_blocks(md_text), start=1):
            sources.append((f"{name}#{idx}", block.source))

    p11_raw = re.sub(
        r'\{\.highlight badge="[^"]*"\}',
        "{.highlight}",
        (fixtures_root / "decks" / "phase11" / "draft.md").read_text(encoding="utf-8"),
    )
    for idx, block in enumerate(find_diagram_blocks(p11_raw), start=1):
        sources.append((f"phase11#{idx}", block.source))

    # Nested two-root + 3rd-root + external transition diagram where heuristic height stacked roots
    sources.append(
        (
            "nested-two-root-transition",
            "type: deployment\n"
            "style: cloud\n"
            "legend: none\n"
            "nodes:\n"
            "  - {id: gcp, label: 'Google Cloud', technology: 'Target region', contains: [proj]}\n"
            "  - {id: proj, label: 'Tracking project', technology: 'Shared VPC', contains: [gke, vpn]}\n"
            "  - {id: gke, label: 'GKE Autopilot', technology: 'Private cluster', contains: [w1, w2]}\n"
            "  - {id: azure, label: 'Microsoft Azure', technology: 'Current region', contains: [vnet]}\n"
            "  - {id: vnet, label: 'Hub VNet', technology: 'Firewall and DNS', contains: [gw, fw]}\n"
            "  - {id: brk_root, label: 'Broker vendor', technology: 'Managed', contains: [brk]}\n"
            "elements:\n"
            "  - {id: w1, kind: container, label: 'Ingest', technology: 'Container'}\n"
            "  - {id: w2, kind: container, label: 'Matcher', technology: 'Container'}\n"
            "  - {id: vpn, kind: container, label: 'Cloud VPN', technology: 'HA'}\n"
            "  - {id: gw, kind: container, label: 'VPN gateway', technology: 'Active'}\n"
            "  - {id: fw, kind: container, label: 'Firewall', technology: 'Egress'}\n"
            "  - {id: brk, kind: queue, label: 'Event broker', technology: 'Kafka'}\n"
            "  - {id: ext, kind: system, external: true, label: 'Carriers'}\n"
            "relations:\n"
            "  - {from: w1, to: vpn, label: 'Traffic', step: 1}\n"
            "  - {from: vpn, to: gw, label: 'IPsec', step: 2}\n"
            "  - {from: gw, to: fw, label: 'Inspect', step: 3}\n"
            "  - {from: fw, to: brk, label: 'Events', step: 4}\n"
            "  - {from: fw, to: ext, label: 'HTTPS', step: 5}\n",
        )
    )

    for label, source in sources:
        diag = parse_diagram(source)
        land_diag = diag.model_copy(update={"orientation": "landscape"})
        land_scene = build_scene(land_diag, caption=False)
        land_pt = scene_min_font_size(land_scene) * min(
            region[0] / land_scene.width, region[1] / land_scene.height
        )

        slide_scene = build_scene(diag, caption=False, region=region)
        slide_pt = scene_min_font_size(slide_scene) * min(
            region[0] / slide_scene.width, region[1] / slide_scene.height
        )
        assert slide_pt >= land_pt - 1e-6, (
            f"{label}: slide region smallest text {slide_pt:.3f} pt < landscape {land_pt:.3f} pt"
        )
        errors = [p for p in check_diagram(diag, region=region) if p.severity == "error"]
        assert not errors, (label, errors)


def test_review1_lead_measured_with_brand_body_size_12(deck_project: Path) -> None:
    import json

    from docforge.renderers.base import parse_draft_markdown
    from docforge.renderers.pptx_renderer import PptxRenderer

    brand_dir = deck_project / "resources" / "brand"
    brand_dir.mkdir(parents=True, exist_ok=True)
    (brand_dir / "tokens.json").write_text(
        json.dumps({"type": {"body_size_pt": 12}}), encoding="utf-8"
    )

    # 3 bullets that fit the lead at 14.5 pt (125 pt < 160 pt) but overflow at 17.4 pt (214 pt > 160 pt)
    long_bullet = (
        " Depots upload handheld scanner batches across regional hubs on independent schedules "
        "while preserving strict ordering guarantees across the active event stream. "
        "Every depot must remain observable during the cutover window."
    )
    over_at_12 = (
        "---\n"
        "title: 'Brand Size 12 Deck'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "---\n\n"
        "<!-- layout: content -->\n"
        "# Lead scaled with brand body size\n\n"
        f"- First:{long_bullet}\n"
        f"- Second:{long_bullet}\n"
        f"- Third:{long_bullet}\n\n"
        "| Measure | Target |\n"
        "| :--- | :--- |\n"
        "| Latency | 10 ms |\n\n"
        "Source: Plan\n"
    )
    deck_dir = deck_project / "workspace" / "presentation" / "brand-12-drop"
    deck_dir.mkdir(parents=True, exist_ok=True)
    draft = deck_dir / "draft.md"
    draft.write_text(over_at_12, encoding="utf-8")

    report = DocumentValidator().validate_package(
        draft, output_dir=deck_dir, generate_previews=False, root=deck_project
    )
    dropped = [i for i in report.issues if i.rule == "deck_content_dropped"]
    assert dropped, f"Expected deck_content_dropped at body_size_pt=12, got: {report.issues}"

    # Short 1-bullet lead fits at body_size_pt=12, validates clean, and renders at 17.4 pt
    ok_dir = deck_project / "workspace" / "presentation" / "brand-12-ok"
    ok_dir.mkdir(parents=True, exist_ok=True)
    ok_draft = ok_dir / "draft.md"
    ok_draft.write_text(
        "---\n"
        "title: 'Brand Size 12 OK'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "---\n\n"
        "<!-- layout: content -->\n"
        "# Short lead at size 12\n\n"
        "- Concise lead line above the table.\n\n"
        "| Measure | Target |\n"
        "| :--- | :--- |\n"
        "| Latency | 10 ms |\n\n"
        "Source: Plan\n",
        encoding="utf-8",
    )
    ok_pptx = ok_dir / "draft.pptx"
    assert PptxRenderer().render(
        parse_draft_markdown(ok_draft, root=deck_project), ok_pptx, deck_project / "templates"
    ).success
    prs = Presentation(str(ok_pptx))
    lead_shape = next((sh for sh in prs.slides[0].shapes if sh.name == "Content lead"), None)
    assert lead_shape is not None
    # 14.5 pt scaled by the brand's 12 pt over the platform's 9.5 pt body
    assert lead_shape.text_frame.paragraphs[0].runs[0].font.size.pt == pytest.approx(14.5 * 12 / 9.5, abs=0.1)


def test_review1_place_region_rows_never_overlaps_blocks() -> None:
    from diagramforge import parse_diagram
    from diagramforge.deployment import _Block, _place_region_rows_by_element_links

    def assert_no_block_overlap(blocks: list[_Block], offsets: list[tuple[int, int]]) -> None:
        rects = [
            (r, c, max(1, b.height), max(1, b.width))
            for b, (r, c) in zip(blocks, offsets, strict=False)
        ]
        for i in range(len(rects)):
            r1, c1, h1, w1 = rects[i]
            for j in range(i + 1, len(rects)):
                r2, c2, h2, w2 = rects[j]
                overlaps = (
                    r1 < r2 + h2 and r2 < r1 + h1 and c1 < c2 + w2 and c2 < c1 + w1
                )
                assert not overlaps, f"Block {i} {rects[i]} overlaps block {j} {rects[j]}: {offsets}"

    # Exact repro from Review 1: 4 columns, row 0 has block A at column 1,
    # row 1 has two blocks 2 columns wide, A links to the first.
    diag = parse_diagram(
        "type: deployment\n"
        "nodes:\n"
        "  - {id: a, label: A, contains: [ea]}\n"
        "  - {id: b1, label: B1, contains: [e1, e2]}\n"
        "  - {id: b2, label: B2, contains: [e3, e4]}\n"
        "elements:\n"
        "  - {id: ea, kind: container, label: EA, technology: Go}\n"
        "  - {id: e1, kind: container, label: E1, technology: Go}\n"
        "  - {id: e2, kind: container, label: E2, technology: Go}\n"
        "  - {id: e3, kind: container, label: E3, technology: Go}\n"
        "  - {id: e4, kind: container, label: E4, technology: Go}\n"
        "relations:\n"
        "  - {from: ea, to: e1, label: Links}\n"
    )
    blocks = [
        _Block({"ea": (0, 0)}, width=1, height=1),
        _Block({"e1": (0, 0), "e2": (0, 1)}, width=2, height=1),
        _Block({"e3": (0, 0), "e4": (0, 1)}, width=2, height=1),
    ]
    initial_offsets = [(0, 1), (1, 0), (1, 2)]
    placed_offsets = _place_region_rows_by_element_links(diag, blocks, initial_offsets, columns=4)
    assert_no_block_overlap(blocks, placed_offsets)


def test_review1_diagram_regions_keyed_by_id_or_line_with_fallback_and_error_handling(
    deck_project: Path,
) -> None:
    from diagramforge import find_diagram_blocks, parse_diagram

    from docforge.renderers.base import parse_draft_markdown
    from docforge.renderers.pptx_renderer import deck_diagram_regions

    deck_dir = deck_project / "workspace" / "presentation" / "region-map"
    deck_dir.mkdir(parents=True, exist_ok=True)
    draft = deck_dir / "draft.md"
    draft.write_text(
        "---\n"
        "title: 'Region Keying'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "---\n\n"
        "<!-- layout: content -->\n"
        "# Slide with lead and diagram\n\n"
        "- Short lead line shrinking the diagram region\n\n"
        "```diagram\n"
        "type: c4-context\n"
        "id: lead-diag\n"
        "elements:\n"
        "  - {id: a, kind: system, label: Alpha, description: First}\n"
        "```\n\n"
        "---\n\n"
        "<!-- layout: content -->\n"
        "# Full body diagram\n\n"
        "```diagram\n"
        "type: c4-context\n"
        "id: full-diag\n"
        "elements:\n"
        "  - {id: b, kind: system, label: Beta, description: Second}\n"
        "```\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft, root=deck_project)
    region_map = deck_diagram_regions(ir, deck_project)
    blocks = find_diagram_blocks(ir.markdown_content)
    assert len(blocks) == 2

    r_lead, warn_lead = region_map.resolve(
        diagram_id=parse_diagram(blocks[0].source).id,
        line=ir.body_line_offset + blocks[0].line,
    )
    r_full, warn_full = region_map.resolve(
        diagram_id=parse_diagram(blocks[1].source).id,
        line=ir.body_line_offset + blocks[1].line,
    )
    assert warn_lead is None
    assert warn_full is None
    assert r_lead[1] < r_full[1]

    # Unmatched diagram falls back to full body region with a warning, never another slide's region
    r_fallback, warn_fallback = region_map.resolve(diagram_id="missing-id", line=9999)
    assert r_fallback == r_full
    assert warn_fallback is not None

    # Corrupt base.pptx is caught and reported as a validation error in checker.py, never a crash
    corrupt_project = deck_project / "corrupt_subproject"
    (corrupt_project / "templates" / "presentation").mkdir(parents=True, exist_ok=True)
    (corrupt_project / "templates" / "presentation" / "base.pptx").write_bytes(b"not-a-zip")
    c_dir = corrupt_project / "workspace" / "presentation" / "bad"
    c_dir.mkdir(parents=True, exist_ok=True)
    c_draft = c_dir / "draft.md"
    c_draft.write_text(draft.read_text(encoding="utf-8"), encoding="utf-8")

    report = DocumentValidator().validate_package(
        c_draft, output_dir=c_dir, generate_previews=False, root=corrupt_project
    )
    assert not report.is_valid
    assert any(i.level == "error" for i in report.issues)


def test_review1_split_content_lead_uses_deck_parser_and_validator_opens_base_once(
    deck_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import inspect

    import docforge.validate.deck as validate_deck_mod
    from docforge.deck import parse_deck_slides
    from docforge.models.document import ValidationReport
    from docforge.renderers.base import parse_draft_markdown
    from docforge.renderers.pptx_renderer import (
        open_base_presentation,
        split_content_lead,
    )

    # split_content_lead imports regexes/table check from deck.py rather than compiling its own
    src = inspect.getsource(split_content_lead)
    assert "re.compile" not in src

    slides = parse_deck_slides(
        "<!-- layout: content -->\n"
        "# Lead before table\n"
        "Short intro.\n\n"
        "| Option | Fit |\n"
        "| :--- | :--- |\n"
        "| Managed | Yes |\n"
    )
    lead, after = split_content_lead(slides[0])
    assert len(lead) == 1 and not after

    # DeckValidator.check opens the base presentation once per validation run
    deck_dir = deck_project / "workspace" / "presentation" / "open-once"
    deck_dir.mkdir(parents=True, exist_ok=True)
    draft = deck_dir / "draft.md"
    draft.write_text(
        "---\n"
        "title: 'Open Base Once'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "variants:\n"
        "  - full\n"
        "  - share\n"
        "---\n\n"
        "<!-- layout: content -->\n"
        "# Diagram slide\n\n"
        "```diagram\n"
        "type: c4-context\n"
        "elements:\n"
        "  - {id: a, kind: system, label: Alpha, description: System}\n"
        "```\n\n"
        "---\n\n"
        "<!-- layout: content -->\n"
        "# Table slide\n\n"
        "- Short lead\n\n"
        "| Col | Val |\n"
        "| :--- | :--- |\n"
        "| One | Two |\n\n"
        "Source: Plan\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft, root=deck_project)
    calls = 0

    def counting_open(profile, root):
        nonlocal calls
        calls += 1
        return open_base_presentation(profile, root)

    monkeypatch.setattr(validate_deck_mod, "open_base_presentation", counting_open)
    rep = ValidationReport(target_path=draft, is_valid=True, issues=[])
    validate_deck_mod.DeckValidator().check(
        ir, output_dir=None, root=deck_project, report=rep, generate_previews=False
    )
    assert calls == 1


def test_review1_pptx_extractor_preserves_bullet_levels_and_escapes_headings_and_rules(
    tmp_path: Path,
) -> None:
    import base64
    import io

    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE

    from docforge.deck import parse_deck_slides

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])  # Title and Content
    slide.shapes.title.text = "Nested Bullets and Escapes"

    body_tf = slide.placeholders[1].text_frame
    p0 = body_tf.paragraphs[0]
    p0.text = "Root item"
    p0.level = 0
    p1 = body_tf.add_paragraph()
    p1.text = "Child item"
    p1.level = 1
    p2 = body_tf.add_paragraph()
    p2.text = "Grandchild item"
    p2.level = 2

    tb = slide.shapes.add_textbox(Inches(1.0), Inches(4.2), Inches(6.0), Inches(1.5))
    tb_tf = tb.text_frame
    tb_tf.paragraphs[0].text = "#1 priority target"
    tb_p2 = tb_tf.add_paragraph()
    tb_p2.text = "---"
    tb_p3 = tb_tf.add_paragraph()
    tb_p3.text = "### Heading lookalike"

    # Add a chart and a tiny 1x1 PNG picture (both should be skipped cleanly)
    chart_data = CategoryChartData()
    chart_data.categories = ["Q1"]
    chart_data.add_series("Series 1", (42,))
    slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(6.5), Inches(1.5), Inches(2.5), Inches(2.0), chart_data
    )
    png_1x1 = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    slide.shapes.add_picture(io.BytesIO(png_1x1), Inches(6.5), Inches(4.0), Inches(0.5), Inches(0.5))

    pptx_path = tmp_path / "escapes.pptx"
    prs.save(str(pptx_path))

    extracted = extract_to_markdown(pptx_path)
    assert "- Root item\n  - Child item\n    - Grandchild item" in extracted
    assert r"\#1 priority target" in extracted
    assert r"\---" in extracted
    assert r"\### Heading lookalike" in extracted
    assert "Series 1" not in extracted

    # Extracted Markdown has no unescaped '---' slide separator
    assert len(parse_deck_slides(extracted, strict=False)) == 1
