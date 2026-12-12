"""Tests for Platform M2 first-class deck layouts, kickers, appendices, and variants."""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path
from typing import Optional

import pypdf
import pytest
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from support import builtin_templates
from typer.testing import CliRunner

from docforge import api
from docforge.cli import app
from docforge.deck import (
    DeckSyntaxError,
    parse_deck_slides,
    prepare_variant_slides,
)
from docforge.ingest.extractors import compute_file_sha256
from docforge.renderers.base import DraftError, parse_draft_markdown
from docforge.renderers.pptx_renderer import PptxRenderer, placeholder_left_inset
from docforge.validate.checker import DocumentValidator

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_DIR = REPO_ROOT / "examples" / "presentation" / "architecture-deck"
runner = CliRunner()


@pytest.fixture
def deck_project(tmp_path: Path, monkeypatch) -> Path:
    """Isolated DocForge project root with the built-in presentation template."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "workspace" / "presentation").mkdir(parents=True, exist_ok=True)
    (tmp_path / "templates" / "presentation").mkdir(parents=True, exist_ok=True)
    (tmp_path / "published").mkdir(parents=True, exist_ok=True)
    base_src = builtin_templates() / "presentation" / "base.pptx"
    shutil.copy2(base_src, tmp_path / "templates" / "presentation" / "base.pptx")
    return tmp_path


def write_deck(
    project: Path,
    slug: str,
    body: str,
    *,
    language: str = "en",
    variants: Optional[list[str]] = None,
    brand: Optional[str] = None,
    extra_frontmatter: str = "",
) -> Path:
    folder = project / "workspace" / "presentation" / slug
    folder.mkdir(parents=True, exist_ok=True)
    variants_yaml = (
        "variants:\n" + "".join(f"  - {v}\n" for v in variants)
        if variants is not None
        else ""
    )
    brand_yaml = f"brand: '{brand}'\n" if brand else ""
    frontmatter = (
        "---\n"
        "title: 'Order Service Migration'\n"
        "doc_type: 'presentation'\n"
        f"language: '{language}'\n"
        "template: 'modern'\n"
        "date: '2026-11-20'\n"
        f"{variants_yaml}"
        f"{brand_yaml}"
        f"{extra_frontmatter}"
        "---\n\n"
    )
    draft = folder / "draft.md"
    draft.write_text(frontmatter + body, encoding="utf-8")
    return draft


def slide_texts(slide) -> list[str]:
    texts = []
    for shape in slide.shapes:
        if shape.has_text_frame and shape.text_frame.text.strip():
            texts.append(shape.text_frame.text)
        if getattr(shape, "has_table", False) and shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        texts.append(cell.text.strip())
    return texts


# ---------------------------------------------------------------------------
# 1. Parsing valid syntax & malformed input with line numbers
# ---------------------------------------------------------------------------


def test_parse_timeline_numeric_and_non_numeric_modes():
    md_numeric = (
        "<!-- layout: timeline -->\n"
        "Kicker: Delivery roadmap\n"
        "# Overlapping phases\n"
        "- Assess | W1–2 | gate G1: inventory, risks\n"
        "- Plan | W2–5 | gate G2: landing zone, pipelines\n"
        "- Deploy | W4-12 | gates G3–G5: Dev, Test, Prod\n"
    )
    slides = parse_deck_slides(md_numeric)
    assert len(slides) == 1
    s = slides[0]
    assert s.layout == "timeline"
    assert s.kicker == "Delivery roadmap"
    assert len(s.timeline_phases) == 3
    assert s.timeline_axis is not None
    assert (s.timeline_axis.unit, s.timeline_axis.start, s.timeline_axis.end) == ("W", 1, 12)
    assert s.timeline_phases[0].name == "Assess"
    assert s.timeline_phases[0].gate == "gate G1"
    assert s.timeline_phases[0].details == ["inventory", "risks"]
    assert s.timeline_phases[2].start == 4 and s.timeline_phases[2].end == 12

    # Months and quarters also activate the shared numeric axis
    for span_a, span_b, expected_unit in (("M1–3", "M2–6", "M"), ("Q1–Q2", "Q2–Q4", "Q")):
        parsed = parse_deck_slides(
            f"<!-- layout: timeline -->\n# Schedule\n- First | {span_a}\n- Second | {span_b}\n"
        )[0]
        assert parsed.timeline_axis is not None
        assert parsed.timeline_axis.unit == expected_unit

    # A span with no numbers at all ('later') switches to chevron mode
    md_chevron = (
        "<!-- layout: timeline -->\n"
        "# Four phases, six gates, twelve weeks\n"
        "- Assess | W1–2 | gate G1: inventory, risks\n"
        "- Optimize | later | gate G6: cost, egress\n"
    )
    chevron_slide = parse_deck_slides(md_chevron)[0]
    assert chevron_slide.timeline_axis is None
    assert [p.name for p in chevron_slide.timeline_phases] == ["Assess", "Optimize"]


def test_parse_cards_and_comparison_and_appendix():
    md = (
        "<!-- layout: cards -->\n"
        "Kicker: Architecture options\n"
        "# Three runtime options\n"
        "## Rehost on VMs\n"
        "- Minimal changes\n"
        "## Managed Kubernetes {.highlight}\n"
        "- GitOps deployment\n"
        "- Queue-based scaling\n"
        "\n---\n\n"
        "<!-- layout: comparison -->\n"
        "# Matrix\n"
        "| Criterion | VMs | Kubernetes |\n"
        "| :--- | :--- | :--- |\n"
        "| **Toil** | High | Low |\n"
        "| Verdict {.highlight} | Legacy | Target |\n"
        "| Cost | Baseline | Optimized | {.highlight}\n"
        "\n---\n\n"
        "<!-- layout: appendix -->\n"
        "# Appendix\n"
        "<!-- appendix-index -->\n"
        "\n---\n\n"
        "# Deep dive one\n"
        "- Detail A\n"
        "\n---\n\n"
        "<!-- private -->\n"
        "# Secret backup\n"
        "- Internal detail\n"
    )
    slides = parse_deck_slides(md)
    assert len(slides) == 5

    cards_slide = slides[0]
    assert cards_slide.kicker == "Architecture options"
    assert [(c.title, c.highlight, len(c.bullets)) for c in cards_slide.cards] == [
        ("Rehost on VMs", False, 1),
        ("Managed Kubernetes", True, 2),
    ]

    comp_slide = slides[1]
    assert comp_slide.highlighted_rows == [1, 2, 3]
    assert "{.highlight}" not in " ".join(cell for row in comp_slide.table_rows for cell in row)

    app_divider = slides[2]
    assert app_divider.appendix_label is None
    assert app_divider.appendix_entries == [("A1", "Deep dive one"), ("A2", "Secret backup")]
    assert slides[3].appendix_label == "A1"
    assert slides[4].appendix_label == "A2"
    assert slides[4].private is True

    share_slides = prepare_variant_slides(slides, "share")
    assert len(share_slides) == 4
    assert share_slides[2].appendix_entries == [("A1", "Deep dive one")]
    assert share_slides[3].appendix_label == "A1"


@pytest.mark.parametrize(
    ("markdown", "expected_line", "snippet"),
    [
        (
            "<!-- layout: timeline -->\n# Title\n- Missing pipe separator\n",
            3,
            "malformed timeline item",
        ),
        (
            "<!-- layout: timeline -->\n# Title\n- Assess | W1–2 | G1 | extra\n",
            3,
            "too many '|'",
        ),
        (
            "<!-- layout: timeline -->\n# Title\n- | W1–2\n",
            3,
            "missing a phase name",
        ),
        (
            "<!-- layout: timeline -->\n# Title\n- Assess |   | gate G1\n",
            3,
            "missing a span",
        ),
        (
            "<!-- layout: timeline -->\n# Title\n- Assess | W5–2\n",
            3,
            "ends at 2 before it starts at 5",
        ),
        (
            "<!-- layout: timeline -->\n# Title\n- Assess | W1–M3\n",
            3,
            "mixes different units",
        ),
        (
            "<!-- layout: timeline -->\n# Title\nPlain paragraph instead of phase\n",
            3,
            "unexpected line in 'timeline'",
        ),
        (
            "<!-- layout: cards -->\n# Title\n- Bullet before card heading\n## Card A\n- Point\n",
            3,
            "before any '## Card' heading",
        ),
        (
            "<!-- layout: cards -->\n# Title\n## Card A {.featured}\n- Point\n## Card B\n- Point\n",
            3,
            "unknown attribute '{.featured}'",
        ),
        (
            "<!-- layout: cards -->\n# Title\n### Wrong level\n- Point\n",
            3,
            "must use '## Title'",
        ),
        (
            "<!-- layout: cards -->\n# Title\n## Card A\nPlain text not a bullet\n",
            4,
            "unexpected text in 'cards'",
        ),
        (
            "<!-- layout: comparison -->\n# Title without a table\n",
            1,
            "requires a Markdown table",
        ),
        (
            "<!-- layout: comparison -->\n# Title\n| Col A | Col B |\n| --- | --- |\n| Broken row without end pipe\n",
            5,
            "missing closing '|'",
        ),
        (
            "<!-- layout: comparison -->\n# Title\n| Col A | Col B |\n| --- | --- |\n| Row {.wrong} | Val |\n",
            5,
            "unknown attribute '{.wrong}'",
        ),
        (
            "<!-- layout: content -->\nKicker:   \n# Title\n- Point\n",
            2,
            "empty 'Kicker:'",
        ),
        (
            "<!-- layout: content -->\nKicker: One\nKicker: Two\n# Title\n- Point\n",
            3,
            "duplicate 'Kicker:'",
        ),
    ],
)
def test_malformed_syntax_reports_clear_error_with_exact_line_number(
    deck_project: Path, markdown: str, expected_line: int, snippet: str
):
    with pytest.raises(DeckSyntaxError) as exc_info:
        parse_deck_slides(markdown)
    err = exc_info.value
    assert err.line == expected_line
    assert f"line {expected_line}" in str(err)
    assert snippet in str(err)

    # Also verify line offset tracking through draft frontmatter + api.validate (--json shape)
    draft = write_deck(deck_project, "malformed", markdown)
    ir = parse_draft_markdown(draft, root=deck_project)
    expected_draft_line = ir.body_line_offset + expected_line
    val = api.validate(draft, generate_previews=False)
    syntax_problems = [p for p in val.problems if p.code == "deck_syntax"]
    assert syntax_problems, val.problems
    assert syntax_problems[0].line == expected_draft_line
    assert f"line {expected_draft_line}" in syntax_problems[0].message


def test_invalid_frontmatter_variants_rejected(deck_project: Path):
    bad_variant = write_deck(deck_project, "bad-var", "# Title\n", extra_frontmatter="variants: [unknown]\n")
    with pytest.raises(DraftError, match="variants"):
        parse_draft_markdown(bad_variant, root=deck_project)

    empty_variant = write_deck(deck_project, "empty-var", "# Title\n", extra_frontmatter="variants: []\n")
    with pytest.raises(DraftError, match="variants"):
        parse_draft_markdown(empty_variant, root=deck_project)


# ---------------------------------------------------------------------------
# 2. Rendering shapes, text, and brand token colours
# ---------------------------------------------------------------------------


def test_timeline_renders_overlapping_bars_and_chevrons(deck_project: Path):
    body = (
        "<!-- layout: timeline -->\n"
        "Kicker: Delivery approach\n"
        "# Numeric overlapping phases\n"
        "- Assess | W1–2 | gate G1: inventory, risks\n"
        "- Plan | W2–5 | gate G2: landing zone, pipelines\n"
        "- Deploy | W4–12 | gate G3: Dev, Test, Prod\n"
        "\nSource: Project plan\n"
        "\n---\n\n"
        "<!-- layout: timeline -->\n"
        "# Chevron phases\n"
        "- Assess | W1–2 | gate G1: inventory\n"
        "- Optimize | later | gate G2: FinOps\n"
        "\nSource: Project plan\n"
    )
    draft = write_deck(deck_project, "timeline-shapes", body)
    out = draft.parent / "draft.pptx"
    assert PptxRenderer().render(parse_draft_markdown(draft, root=deck_project), out, deck_project / "templates").success

    prs = Presentation(str(out))
    assert len(prs.slides) == 2

    # Slide 1: shared numeric axis with overlapping horizontal bars + diamond gates + kicker
    s0 = prs.slides[0]
    by_name0 = {shape.name: shape for shape in s0.shapes}
    assert "Kicker" in by_name0
    assert by_name0["Kicker"].text_frame.text == "Delivery approach"
    assert by_name0["Kicker"].top < s0.shapes.title.top
    assert s0.shapes.title.width > 0 and s0.shapes.title.height > 0
    kicker_text_left = by_name0["Kicker"].left + (by_name0["Kicker"].text_frame.margin_left or 0)
    title_text_left = s0.shapes.title.left + placeholder_left_inset(s0.shapes.title, prs, s0.slide_layout)
    assert abs(kicker_text_left - title_text_left) <= 12700  # within 1 pt (12700 EMU)

    bar1 = by_name0["Timeline bar 1"]
    bar2 = by_name0["Timeline bar 2"]
    bar3 = by_name0["Timeline bar 3"]
    # W1-2 overlaps W2-5 horizontally, and W2-5 overlaps W4-12 horizontally
    assert bar1.left < bar2.left < (bar1.left + bar1.width)
    assert bar2.left < bar3.left < (bar2.left + bar2.width)
    assert by_name0["Timeline gate marker 1"].auto_shape_type == MSO_SHAPE.DIAMOND
    all_text0 = "\n".join(slide_texts(s0))
    for expected in ("Phase · Weeks", "W1", "W12", "Assess", "Plan", "Deploy", "gate G1", "landing zone"):
        assert expected in all_text0

    # Slide 2: evenly spaced chevrons (pentagon + chevron)
    s1 = prs.slides[1]
    by_name1 = {shape.name: shape for shape in s1.shapes}
    chev1 = by_name1["Timeline chevron 1"]
    chev2 = by_name1["Timeline chevron 2"]
    assert chev1.auto_shape_type == MSO_SHAPE.PENTAGON
    assert chev2.auto_shape_type == MSO_SHAPE.CHEVRON
    assert chev1.width == chev2.width
    assert chev2.left > chev1.left


def test_cards_and_comparison_render_expected_shapes_and_highlights(deck_project: Path):
    body = (
        "<!-- layout: cards -->\n"
        "Kicker: Options\n"
        "# Evaluate three runtimes\n"
        "## VMs\n"
        "- Existing scripts\n"
        "## Managed Kubernetes {.highlight}\n"
        "- Declarative rollouts\n"
        "- Queue autoscaling\n"
        "## Serverless\n"
        "- Scale to zero\n"
        "\n---\n\n"
        "<!-- layout: comparison -->\n"
        "# Runtime comparison\n"
        "| Criterion description | VMs | Kubernetes |\n"
        "| :--- | :--- | :--- |\n"
        "| Setup | Fast | Medium |\n"
        "| **Operations** | Manual | Automated |\n"
        "| Verdict {.highlight} | Retire | Recommended |\n"
    )
    draft = write_deck(deck_project, "cards-comp", body)
    out = draft.parent / "draft.pptx"
    assert PptxRenderer().render(parse_draft_markdown(draft, root=deck_project), out, deck_project / "templates").success

    prs = Presentation(str(out))
    cards_slide = prs.slides[0]
    shapes = {shape.name: shape for shape in cards_slide.shapes}
    card1 = shapes["Card 1"]
    card2 = shapes["Card 2"]
    assert card1.auto_shape_type == MSO_SHAPE.ROUNDED_RECTANGLE
    assert card2.auto_shape_type == MSO_SHAPE.ROUNDED_RECTANGLE
    # Highlighted card has thicker accent border and Recommended badge
    assert card2.line.width > card1.line.width
    assert "Card 2 badge" in shapes
    assert shapes["Card 2 badge"].text_frame.text == "Recommended"
    assert "Card 1 badge" not in shapes

    # Comparison slide: proportional widths, first column bold, highlighted rows filled distinctly
    comp_slide = prs.slides[1]
    tbl = next(s.table for s in comp_slide.shapes if s.has_table)
    assert tbl.columns[0].width > tbl.columns[1].width
    # First column of every data row is bold
    for r_idx in (1, 2, 3):
        assert tbl.cell(r_idx, 0).text_frame.paragraphs[0].runs[0].font.bold is True
    normal_fill = tbl.cell(1, 1).fill.fore_color.rgb
    bold_hi_fill = tbl.cell(2, 1).fill.fore_color.rgb
    attr_hi_fill = tbl.cell(3, 1).fill.fore_color.rgb
    assert bold_hi_fill == attr_hi_fill
    assert bold_hi_fill != normal_fill


def test_theme_colours_come_from_brand_tokens(deck_project: Path):
    custom_brand = {
        "color": {
            "heading": {"light": "#1E3A2F", "print": "#1E3A2F"},
            "accent": {"light": "#0F766E", "print": "#0F766E"},
            "accent_solid": {"light": "#1E3A2F", "print": "#1E3A2F"},
        }
    }
    brand_path = deck_project / "custom-brand.json"
    brand_path.write_text(json.dumps(custom_brand), encoding="utf-8")

    body = (
        "<!-- layout: cards -->\n"
        "Kicker: Brand check\n"
        "# Custom palette\n"
        "## Option A\n"
        "- Baseline\n"
        "## Option B {.highlight}\n"
        "- Selected\n"
        "\n---\n\n"
        "<!-- layout: comparison -->\n"
        "# Table palette\n"
        "| Aspect | A | B |\n"
        "| :--- | :--- | :--- |\n"
        "| **Winner** | No | Yes |\n"
        "\n---\n\n"
        "<!-- layout: timeline -->\n"
        "# Timeline palette\n"
        "- Build | W1–3 | gate G1: cluster\n"
        "\nSource: Internal\n"
    )
    draft = write_deck(deck_project, "branded", body, brand="custom-brand.json")
    out = draft.parent / "draft.pptx"
    res = PptxRenderer().render(parse_draft_markdown(draft, root=deck_project), out, deck_project / "templates")
    assert res.success, res.error_message

    prs = Presentation(str(out))
    expected_heading = RGBColor.from_string("1E3A2F")
    expected_accent = RGBColor.from_string("0F766E")

    s_cards = {s.name: s for s in prs.slides[0].shapes}
    assert s_cards["Kicker"].text_frame.paragraphs[0].runs[0].font.color.rgb == expected_accent
    assert s_cards["Card 2"].line.color.rgb == expected_accent
    assert s_cards["Card 2 badge"].fill.fore_color.rgb == expected_accent

    tbl = next(s.table for s in prs.slides[1].shapes if s.has_table)
    assert tbl.cell(0, 0).fill.fore_color.rgb == expected_heading
    # Highlighted row blends custom accent (#0F766E) over canvas (#FFFFFF) -> #DCEDE9 (not default blue!)
    hi_rgb = tbl.cell(1, 1).fill.fore_color.rgb
    assert hi_rgb[1] > hi_rgb[0]  # green channel dominates over red for teal #0F766E

    s_timeline = {s.name: s for s in prs.slides[2].shapes}
    assert s_timeline["Timeline bar 1"].fill.fore_color.rgb == expected_heading


# ---------------------------------------------------------------------------
# 3. Spanish labels & Appendix numbering
# ---------------------------------------------------------------------------


def test_spanish_labels_and_appendix_numbering(deck_project: Path):
    body = (
        "<!-- layout: cards -->\n"
        "Kicker: Opciones de plataforma\n"
        "# Evaluación de ejecución\n"
        "## Máquinas virtuales\n"
        "- Operación manual\n"
        "## Kubernetes gestionado {.highlight}\n"
        "- Despliegue declarativo\n"
        "\n---\n\n"
        "<!-- layout: timeline -->\n"
        "# Cronograma por semanas\n"
        "- Análisis | S1–2 | hito H1: inventario\n"
        "- Ejecución | S2–6 | hito H2: migración\n"
        "\nFuente: Plan técnico\n"
        "\n---\n\n"
        "<!-- layout: appendix -->\n"
        "# Respaldo técnico\n"
        "<!-- appendix-index -->\n"
        "\n---\n\n"
        "# Detalle de red\n"
        "- Enlace privado\n"
        "\n---\n\n"
        "# Plan de reversión\n"
        "- Retorno en minutos\n"
    )
    draft = write_deck(deck_project, "es-deck", body, language="es")
    out = draft.parent / "draft.pptx"
    assert PptxRenderer().render(parse_draft_markdown(draft, root=deck_project), out, deck_project / "templates").success

    prs = Presentation(str(out))
    assert len(prs.slides) == 5

    # Spanish badge on highlighted card
    s0 = {s.name: s for s in prs.slides[0].shapes}
    assert s0["Card 2 badge"].text_frame.text == "Recomendado"

    # Spanish timeline axis label and Fuente:
    s1_texts = "\n".join(slide_texts(prs.slides[1]))
    assert "Fase · Semanas" in s1_texts
    assert "Fuente: Plan técnico" in s1_texts
    assert not any(s.name == "Appendix number" for s in prs.slides[1].shapes)

    # Spanish default kicker 'Anexo' on appendix divider + appendix index entries
    s2_shapes = {s.name: s for s in prs.slides[2].shapes}
    assert s2_shapes["Kicker"].text_frame.text == "Anexo"
    assert prs.slides[2].shapes.title.top < s2_shapes["Appendix index"].top
    s2_texts = "\n".join(slide_texts(prs.slides[2]))
    assert "A1   Detalle de red" in s2_texts
    assert "A2   Plan de reversión" in s2_texts
    assert not any(s.name == "Appendix number" for s in prs.slides[2].shapes)

    # Slides after appendix are numbered A1, A2 in the footer
    s3_shapes = {s.name: s for s in prs.slides[3].shapes}
    s4_shapes = {s.name: s for s in prs.slides[4].shapes}
    assert s3_shapes["Appendix number"].text_frame.text == "A1"
    assert s4_shapes["Appendix number"].text_frame.text == "A2"


# ---------------------------------------------------------------------------
# 4. Variants (full vs share), validation limits, overflow, determinism
# ---------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is required for PDF build")
def test_variants_full_and_share_strip_notes_and_private_slides(deck_project: Path):
    body = (
        "<!-- layout: title -->\n"
        "Kicker: Architecture review\n"
        "# Order Service Migration\n"
        "VM to Kubernetes\n"
        "\nNote:\n"
        "Confidential presenter script for slide one.\n"
        "\n---\n\n"
        "<!-- layout: content -->\n"
        "<!-- private -->\n"
        "# Internal staffing risks\n"
        "- Leave buffer for on-call handoff\n"
        "\nNote:\n"
        "Internal-only discussion.\n"
        "\n---\n\n"
        "<!-- layout: appendix -->\n"
        "# Appendix\n"
        "<!-- appendix-index -->\n"
        "\n---\n\n"
        "<!-- private -->\n"
        "# Private cost breakdown\n"
        "- Internal rates\n"
        "\n---\n\n"
        "# Public runbook summary\n"
        "- Rehearsed cutover steps\n"
        "\nNote:\n"
        "Walk through only if asked.\n"
    )
    draft = write_deck(deck_project, "dual-variant", body, variants=["full", "share"])
    build_res = runner.invoke(app, ["build", str(draft.parent)])
    assert build_res.exit_code == 0, build_res.output

    full_pptx = draft.parent / "draft.pptx"
    full_pdf = draft.parent / "draft.pdf"
    share_pptx = draft.parent / "draft.share.pptx"
    share_pdf = draft.parent / "draft.share.pdf"
    assert full_pptx.is_file() and full_pdf.is_file()
    assert share_pptx.is_file() and share_pdf.is_file()

    # Full deck keeps all 5 slides and speaker notes
    prs_full = Presentation(str(full_pptx))
    assert len(prs_full.slides) == 5
    assert prs_full.slides[0].has_notes_slide
    assert "Confidential presenter script" in prs_full.slides[0].notes_slide.notes_text_frame.text
    assert {s.name: s for s in prs_full.slides[4].shapes}["Appendix number"].text_frame.text == "A2"

    # Share deck strips the 2 private slides (leaving 3), has zero notes slides, and renumbers A1
    prs_share = Presentation(str(share_pptx))
    assert len(prs_share.slides) == 3
    assert all(not sl.has_notes_slide for sl in prs_share.slides)
    with zipfile.ZipFile(share_pptx) as zf:
        assert not any("notesSlide" in name for name in zf.namelist())
    share_all_text = "\n".join(t for sl in prs_share.slides for t in slide_texts(sl))
    assert "Internal staffing risks" not in share_all_text
    assert "Private cost breakdown" not in share_all_text
    assert {s.name: s for s in prs_share.slides[2].shapes}["Appendix number"].text_frame.text == "A1"

    assert len(pypdf.PdfReader(str(full_pdf)).pages) == 5
    assert len(pypdf.PdfReader(str(share_pdf)).pages) == 3

    # Validate checks both variants and generates previews for both
    val_res = runner.invoke(app, ["validate", str(draft.parent)])
    assert val_res.exit_code == 0, val_res.output
    if shutil.which("pdftoppm"):
        assert len(list((draft.parent / "previews").glob("draft_slide-*.png"))) == 5
        assert len(list((draft.parent / "previews").glob("draft.share_slide-*.png"))) == 3

    # Deleting draft.share.pptx fails validate with missing_artifact
    share_pptx.unlink()
    missing_report = DocumentValidator().validate_package(draft, generate_previews=False, root=deck_project)
    assert not missing_report.is_valid
    assert any(i.rule == "missing_artifact" and "draft.share.pptx" in i.message for i in missing_report.issues)


@pytest.mark.parametrize(
    ("body", "expected_rule"),
    [
        (
            "<!-- layout: timeline -->\n# Too many phases\n"
            + "".join(f"- Phase {i} | W{i}\n" for i in range(1, 8))
            + "\nSource: Plan\n",
            "deck_timeline_too_many_phases",
        ),
        (
            "<!-- layout: cards -->\n# Too many cards\n"
            + "".join(f"## Card {i}\n- Point\n" for i in range(1, 8)),
            "deck_cards_count",
        ),
        (
            "<!-- layout: cards -->\n# Only one card\n## Solo\n- Point\n",
            "deck_cards_count",
        ),
        (
            "<!-- layout: cards -->\n# Too many bullets\n## Card A\n"
            + "".join(f"- Bullet {i}\n" for i in range(5))
            + "## Card B\n- Ok\n",
            "deck_card_too_many_bullets",
        ),
    ],
)
def test_layout_item_bounds_fail_with_hint(deck_project: Path, body: str, expected_rule: str):
    draft = write_deck(deck_project, expected_rule, body)
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=deck_project)
    matching = [i for i in report.issues if i.rule == expected_rule]
    assert matching, report.issues
    assert matching[0].level == "error"
    assert "Hint:" in matching[0].message


@pytest.mark.parametrize(
    ("slug", "body"),
    [
        (
            "overflow-timeline",
            "<!-- layout: timeline -->\n# Overflow timeline\n"
            + "- Assess | W1–2 | gate G1: "
            + ", ".join(f"extensive deliverable description item {i} with many wide words" for i in range(18))
            + "\n- Deploy | W3–4 | gate G2: cutover\n\nSource: Plan\n",
        ),
        (
            "overflow-cards",
            "<!-- layout: cards -->\n# Overflow cards\n"
            "## Option One {.highlight}\n"
            + "".join(
                f"- {'Very wide architectural trade-off explanation clause ' * 6}item {i}.\n"
                for i in range(4)
            )
            + "## Option Two\n- Short\n## Option Three\n- Short\n## Option Four\n- Short\n",
        ),
        (
            "overflow-card-title",
            "<!-- layout: cards -->\n# Overflow card title\n"
            "## "
            + " ".join(["A heading that never ends and keeps wrapping"] * 30)
            + "\n- One short point\n## Other\n- Short\n",
        ),
        (
            "overflow-comparison",
            "<!-- layout: comparison -->\n# Overflow comparison\n"
            "| Criterion | Option A | Option B |\n| :--- | :--- | :--- |\n"
            + "".join(
                f"| **Criterion {i}** | Detailed multi-clause trade-off prose for option A row {i} | Detailed prose for option B row {i} |\n"
                for i in range(22)
            ),
        ),
        (
            "overflow-kicker",
            "<!-- layout: content -->\n"
            "Kicker: " + "Very wide repeated kicker eyebrow phrase " * 14 + "\n"
            "# Normal title\n- Normal bullet\n",
        ),
    ],
)
def test_new_layouts_report_overflow(deck_project: Path, slug: str, body: str):
    draft = write_deck(deck_project, slug, body)
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=deck_project)
    assert any(i.rule == "deck_text_overflow" and i.level == "error" for i in report.issues), report.issues


def test_card_and_timeline_panels_fill_the_body_region_and_appendix_order(deck_project: Path):
    from pptx.util import Pt

    from docforge.renderers.pptx_renderer import (
        body_region,
        content_placeholders,
        find_layout,
    )

    # 1. Cards: one bullet or four, the grid fills the body region (R1)
    cards_short = (
        "<!-- layout: cards -->\n"
        "Kicker: Runtime options\n"
        "# Short cards\n"
        "## Option A\n- One short point\n"
        "## Option B {.highlight}\n- One short point\n"
    )
    cards_tall = (
        "<!-- layout: cards -->\n"
        "Kicker: Runtime options\n"
        "# Four-bullet cards\n"
        "## Option A\n- Point one\n- Point two\n- Point three\n- Point four\n"
        "## Option B {.highlight}\n- Point one\n- Point two\n- Point three\n- Point four\n"
    )
    out_short = deck_project / "short_cards.pptx"
    out_tall = deck_project / "tall_cards.pptx"
    renderer = PptxRenderer()
    assert renderer.render(
        parse_draft_markdown(write_deck(deck_project, "c-short", cards_short), root=deck_project),
        out_short,
        deck_project / "templates",
    ).success
    assert renderer.render(
        parse_draft_markdown(write_deck(deck_project, "c-tall", cards_tall), root=deck_project),
        out_tall,
        deck_project / "templates",
    ).success

    prs_short = Presentation(str(out_short))
    prs_tall = Presentation(str(out_tall))
    short_shapes = {s.name: s for s in prs_short.slides[0].shapes}
    tall_shapes = {s.name: s for s in prs_tall.slides[0].shapes}
    short_card = short_shapes["Card 1"]
    tall_card = tall_shapes["Card 1"]
    assert tall_card.height == short_card.height
    layout = find_layout(prs_short, "cards")
    boxes = content_placeholders(layout)
    region = body_region(prs_short, boxes[0] if boxes else None)
    region_bottom = region[1] + region[3]
    for shape in (short_card, tall_card):
        assert abs((shape.top + shape.height) - region_bottom) <= int(Pt(18))
    # Body text grows above the old base size, within the 1.5x token cap
    body_run = short_shapes["Card 1 body"].text_frame.paragraphs[0].runs[0]
    assert body_run.font.size.pt > 10.5
    assert body_run.font.size.pt <= 15.0 + 0.01

    # Kicker left text edge equals title text left edge within 1 EMU-rounded point
    kicker_shape = short_shapes["Kicker"]
    title_shape = prs_short.slides[0].shapes.title
    kicker_left_edge = kicker_shape.left + (kicker_shape.text_frame.margin_left or 0)
    title_left_edge = title_shape.left + placeholder_left_inset(
        title_shape, prs_short, prs_short.slides[0].slide_layout
    )
    assert abs(kicker_left_edge - title_left_edge) <= int(Pt(1))

    # 2. Timeline phase cards fill the remaining height and grow their text (R5)
    tl_short = (
        "<!-- layout: timeline -->\n"
        "# Short timeline\n"
        "- Assess | W1–2 | gate G1: inventory\n"
        "- Deploy | W2–4 | gate G2: cutover\n\nSource: Plan\n"
    )
    tl_tall = (
        "<!-- layout: timeline -->\n"
        "# Detailed timeline\n"
        "- Assess | W1–2 | gate G1: inventory, dependency scan, network CIDR plan, security baseline\n"
        "- Deploy | W2–4 | gate G2: canary pod, lag verification, progressive shift, legacy drain\n\nSource: Plan\n"
    )
    out_tl_short = deck_project / "tl_short.pptx"
    out_tl_tall = deck_project / "tl_tall.pptx"
    assert renderer.render(
        parse_draft_markdown(write_deck(deck_project, "tl-short", tl_short), root=deck_project),
        out_tl_short,
        deck_project / "templates",
    ).success
    assert renderer.render(
        parse_draft_markdown(write_deck(deck_project, "tl-tall", tl_tall), root=deck_project),
        out_tl_tall,
        deck_project / "templates",
    ).success

    prs_tl_s = Presentation(str(out_tl_short))
    prs_tl_t = Presentation(str(out_tl_tall))
    tl_s_shapes = {s.name: s for s in prs_tl_s.slides[0].shapes}
    tl_t_shapes = {s.name: s for s in prs_tl_t.slides[0].shapes}
    panel_s = tl_s_shapes["Timeline detail card 1"]
    panel_t = tl_t_shapes["Timeline detail card 1"]
    gate_s = tl_s_shapes["Timeline gate 1"]
    assert panel_t.height == panel_s.height
    # Gate sits directly under its detail panel (~0.05 in gap), at the region bottom
    assert 0 <= gate_s.top - (panel_s.top + panel_s.height) <= int(Pt(10))
    assert gate_s.top + gate_s.height > int(prs_tl_s.slide_height * 0.85)
    detail_run = next(
        shape.text_frame.paragraphs[0].runs[0]
        for shape in prs_tl_s.slides[0].shapes
        if shape.has_text_frame and shape.text_frame.text.strip() == "inventory"
    )
    assert detail_run.font.size.pt > 9.5

    # 3. Appendix divider: title top < subtitle top < index top, and index runs use accent + body text colours
    app_md = (
        "<!-- layout: appendix -->\n"
        "# Appendix\n"
        "Supporting material\n"
        "<!-- appendix-index -->\n"
        "\n---\n\n"
        "# First backup\n- Detail\n"
    )
    out_app = deck_project / "app_order.pptx"
    assert renderer.render(
        parse_draft_markdown(write_deck(deck_project, "app-order", app_md), root=deck_project),
        out_app,
        deck_project / "templates",
    ).success
    prs_app = Presentation(str(out_app))
    app_slide = prs_app.slides[0]
    app_shapes = {s.name: s for s in app_slide.shapes}
    assert app_slide.shapes.title.top < app_shapes["Appendix subtitle"].top < app_shapes["Appendix index"].top
    idx_runs = app_shapes["Appendix index"].text_frame.paragraphs[0].runs
    assert idx_runs[0].text == "A1" and idx_runs[0].font.bold is True
    assert idx_runs[0].font.color.rgb != idx_runs[1].font.color.rgb


def test_deterministic_bytes_for_new_layouts_and_variants(deck_project: Path):
    body = (
        "<!-- layout: cards -->\n"
        "Kicker: Determinism\n"
        "# Two cards\n"
        "## First\n- Alpha\n"
        "## Second {.highlight}\n- Beta\n"
        "\n---\n\n"
        "<!-- layout: timeline -->\n"
        "# Schedule\n"
        "- Wave A | W1–2 | gate G1: prep\n"
        "- Wave B | W2–4 | gate G2: ship\n"
        "\nSource: Plan\n"
        "\n---\n\n"
        "<!-- layout: comparison -->\n"
        "# Matrix\n"
        "| Item | A | B |\n| :--- | :--- | :--- |\n| **Pick** | No | Yes |\n"
        "\n---\n\n"
        "<!-- layout: appendix -->\n# Appendix\n<!-- appendix-index -->\n"
        "\n---\n\n"
        "<!-- private -->\n# Secret\n- Hidden\n"
        "\n---\n\n"
        "# Public backup\n- Shown\n"
    )
    draft = write_deck(deck_project, "det-m2", body, variants=["full", "share"])
    ir = parse_draft_markdown(draft, root=deck_project)
    renderer = PptxRenderer()

    dir1 = deck_project / "run1"
    dir2 = deck_project / "run2"
    dir1.mkdir()
    dir2.mkdir()
    assert renderer.render(ir, dir1 / "draft.pptx", deck_project / "templates").success
    assert renderer.render(ir, dir2 / "draft.pptx", deck_project / "templates").success

    assert compute_file_sha256(dir1 / "draft.pptx") == compute_file_sha256(dir2 / "draft.pptx")
    assert compute_file_sha256(dir1 / "draft.share.pptx") == compute_file_sha256(dir2 / "draft.share.pptx")


# ---------------------------------------------------------------------------
# 5. CI build & validation of examples/presentation/architecture-deck/
# ---------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is required to build example PDF")
def test_architecture_deck_example_builds_and_validates(tmp_path: Path):
    assert (EXAMPLE_DIR / "draft.md").is_file()
    assert (EXAMPLE_DIR / "sources.yaml").is_file()

    # Copy into a disposable project root so parallel test runs leave the worktree clean
    project = tmp_path / "example-project"
    (project / "workspace").mkdir(parents=True)
    shutil.copytree(builtin_templates(), project / "templates")
    target = project / "examples" / "presentation" / "architecture-deck"
    shutil.copytree(EXAMPLE_DIR, target)

    built = api.build(target)
    assert built.ok, built.problems
    assert (target / "draft.pptx").is_file()
    assert (target / "draft.pdf").is_file()
    assert (target / "draft.share.pptx").is_file()
    assert (target / "draft.share.pdf").is_file()

    prs_full = Presentation(str(target / "draft.pptx"))
    prs_share = Presentation(str(target / "draft.share.pptx"))
    assert len(prs_full.slides) == 10
    assert len(prs_share.slides) == 9
    assert all(not s.has_notes_slide for s in prs_share.slides)

    validated = api.validate(target, generate_previews=True)
    errors = [p for p in validated.problems if p.severity == "error"]
    warnings = [p for p in validated.problems if p.severity == "warning"]
    assert errors == [], errors
    assert warnings == [], warnings

    diagrams = api.diagram(target / "draft.md", check=True)
    assert diagrams.ok
    assert [p for p in diagrams.problems if p.severity in ("error", "warning")] == []
