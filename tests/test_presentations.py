"""Tests for PowerPoint presentations (Phase 8b Part C)."""

import json
import shutil
from pathlib import Path
from typing import Optional

import pytest
from PIL import Image
from pptx import Presentation
from typer.testing import CliRunner

from docforge.cli import app
from docforge.deck import parse_deck_slides
from docforge.packs.presentation.authoring import create_deck_scaffold
from docforge.ingest.extractors import compute_file_sha256
from docforge.models.document import DocumentIR
from docforge.project import find_project_root
from docforge.publish.manager import ReleaseManager
from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.pptx_renderer import PptxRenderer
from docforge.validate.checker import DocumentValidator

runner = CliRunner()


@pytest.fixture
def presentation_project(tmp_path: Path, monkeypatch) -> Path:
    """A clean DocForge project root for presentation tests."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "workspace" / "presentation").mkdir(parents=True, exist_ok=True)
    (tmp_path / "templates" / "presentation").mkdir(parents=True, exist_ok=True)
    (tmp_path / "published").mkdir(parents=True, exist_ok=True)

    # Copy the base template the presentation pack ships
    from support import builtin_templates

    base_src = builtin_templates() / "presentation" / "base.pptx"
    if base_src.is_file():
        shutil.copy2(base_src, tmp_path / "templates" / "presentation" / "base.pptx")
    else:
        from scripts.generate_presentation_template import generate_base_presentation

        generate_base_presentation(tmp_path / "templates" / "presentation" / "base.pptx")

    return tmp_path


def create_presentation_draft(
    directory: Path,
    body: str,
    title: str = "Quarterly Strategy",
    language: str = "es",
    slides: Optional[int] = None,
    topic: Optional[str] = None,
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    draft = directory / "draft.md"
    slides_field = f"slides: {slides}\n" if slides else ""
    topic_field = f"topic: '{topic}'\n" if topic else ""
    frontmatter = (
        "---\n"
        f"title: '{title}'\n"
        "doc_type: 'presentation'\n"
        f"language: '{language}'\n"
        "template: 'modern'\n"
        f"{slides_field}"
        f"{topic_field}"
        "---\n\n"
    )
    draft.write_text(frontmatter + body, encoding="utf-8")
    return draft


def test_full_presentation_with_six_layouts_notes_image_and_table(presentation_project: Path):
    draft_dir = presentation_project / "workspace" / "presentation" / "q4-strategy"
    draft_dir.mkdir(parents=True, exist_ok=True)

    # Create dummy local image
    img = Image.new("RGB", (300, 200), color=(30, 80, 160))
    img.save(str(draft_dir / "diagram.png"))

    body = """<!-- layout: title -->
# Digital Transformation 2026
Executive Roadmap and Architecture

Note:
Welcome executive leadership to the Q4 strategy meeting.

---
<!-- layout: section -->
# Technical Foundations
Modern cloud and deterministic architecture

Note:
Transitioning into core technology updates.

---
<!-- layout: content -->
# Performance Metrics
| Metric | 2025 | 2026 Target |
| --- | --- | --- |
| Availability | 99.9% | 99.99% |
| Latency | 120ms | 45ms |

Note:
Highlight latency reduction through micro-caches.

---
<!-- layout: two-column -->
# Architectural Comparison
<!-- column -->
- Monolithic Deployment
- Weekly Releases
<!-- column -->
- Event-Driven Services
- Continuous Deployment

Note:
Walk through the evolution of deployment pipelines.

---
<!-- layout: image -->
# Target System Topology
![Architecture Diagram](diagram.png)

Note:
Illustrate edge CDN and serverless backend layers.

---
<!-- layout: closing -->
# Thank You
Questions and Strategic Next Steps

Note:
Open the floor for questions from stakeholders.
"""
    draft = create_presentation_draft(draft_dir, body, title="Digital Transformation 2026")

    # Build PPTX and PDF
    res = runner.invoke(app, ["build", str(draft_dir)])
    assert res.exit_code == 0, res.output

    pptx_path = draft_dir / "draft.pptx"
    pdf_path = draft_dir / "draft.pdf"
    assert pptx_path.is_file()
    assert pdf_path.is_file()

    # Re-open with python-pptx and verify all 6 slides
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) == 6

    # Verify slide 1 title & notes
    assert "Digital Transformation 2026" in prs.slides[0].shapes.title.text
    assert "Welcome executive leadership" in prs.slides[0].notes_slide.notes_text_frame.text

    # Verify slide 3 table exists
    tables = [shape.table for shape in prs.slides[2].shapes if shape.has_table]
    assert len(tables) == 1
    assert tables[0].cell(0, 0).text == "Metric"

    # Verify slide 5 image shape exists
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    pictures = [s for s in prs.slides[4].shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    assert len(pictures) >= 1

    # Validate package with previews
    val_res = runner.invoke(app, ["validate", str(draft_dir)])
    assert val_res.exit_code == 0, val_res.output
    previews = list((draft_dir / "previews").glob("draft_slide-*.png"))
    assert len(previews) >= 1


def test_pptx_is_deterministic(presentation_project: Path):
    draft_dir = presentation_project / "workspace" / "presentation" / "det-deck"
    draft = create_presentation_draft(
        draft_dir,
        "<!-- layout: title -->\n# Determinism Test\nSubtitle\n\n---\n<!-- layout: content -->\n# Key Takeaways\n- Point 1\n- Point 2\n",
    )
    ir = parse_draft_markdown(draft, root=presentation_project)

    out1 = draft_dir / "out1.pptx"
    out2 = draft_dir / "out2.pptx"
    renderer = PptxRenderer()
    renderer.render(ir, out1, presentation_project / "templates")
    renderer.render(ir, out2, presentation_project / "templates")

    assert compute_file_sha256(out1) == compute_file_sha256(out2)


def test_custom_pptx_template_layouts_are_used(presentation_project: Path):
    # Create custom template with distinctive custom master layout
    custom_tpl = presentation_project / "custom_theme.pptx"
    custom_prs = Presentation()
    custom_prs.slide_width = 12000000
    custom_prs.slide_height = 8000000
    custom_prs.save(str(custom_tpl))

    (presentation_project / "profiles").mkdir(parents=True, exist_ok=True)
    (presentation_project / "profiles" / "presentation.yaml").write_text(
        "base_pptx: custom_theme.pptx\n", encoding="utf-8"
    )

    draft_dir = presentation_project / "workspace" / "presentation" / "custom-theme-deck"
    draft = create_presentation_draft(draft_dir, "<!-- layout: title -->\n# Custom Template Deck\n")
    ir = parse_draft_markdown(draft, root=presentation_project)
    out = draft_dir / "draft.pptx"
    assert PptxRenderer().render(ir, out, presentation_project / "templates").success

    opened = Presentation(str(out))
    assert opened.slide_width == 12000000
    assert opened.slide_height == 8000000


def test_deck_scaffold_with_topic_and_material(presentation_project: Path):
    sample_file = presentation_project / "notes.txt"
    sample_file.write_text("Cloud architecture facts and latency targets: 50ms, 99.9%.", encoding="utf-8")

    res = runner.invoke(
        app,
        [
            "deck",
            "cloud-arch",
            "--topic",
            "Cloud Architecture",
            "--from",
            str(sample_file),
            "--lang",
            "en",
            "--slides",
            "6",
        ],
    )
    assert res.exit_code == 0, res.output

    deck_dir = presentation_project / "workspace" / "presentation" / "cloud-arch"
    assert (deck_dir / "draft.md").is_file()
    assert (deck_dir / "brief.md").is_file()
    assert (deck_dir / "material" / "notes.md").is_file()
    assert (deck_dir / "material" / "manifest.json").is_file()

    manifest = json.loads((deck_dir / "material" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest[0]["source_name"] == "notes.txt"
    assert manifest[0]["sha256"] == compute_file_sha256(sample_file)


def test_deck_scaffold_topic_only_without_material(presentation_project: Path):
    res = runner.invoke(app, ["deck", "ai-ethics", "--topic", "AI Ethics in Enterprise"])
    assert res.exit_code == 0, res.output

    deck_dir = presentation_project / "workspace" / "presentation" / "ai-ethics"
    assert (deck_dir / "draft.md").is_file()
    assert (deck_dir / "brief.md").is_file()
    assert not (deck_dir / "material").exists()


def test_deck_refuses_to_overwrite_existing(presentation_project: Path):
    runner.invoke(app, ["deck", "existing-deck", "--topic", "Initial Topic"])
    res = runner.invoke(app, ["deck", "existing-deck", "--topic", "Attempted Overwrite"])
    assert res.exit_code == 1
    assert "Refusing to overwrite" in res.output


def test_deck_requires_topic_or_from(presentation_project: Path):
    res = runner.invoke(app, ["deck", "empty-deck"])
    assert res.exit_code == 1
    assert "requires --topic, --from or both" in res.output


def test_validation_catches_unsupported_figure_when_material_present(presentation_project: Path):
    sample_file = presentation_project / "data.txt"
    sample_file.write_text("Official metric: 100 users in 2026.", encoding="utf-8")
    runner.invoke(app, ["deck", "metric-deck", "--topic", "Metric Analysis", "--from", str(sample_file)])

    deck_dir = presentation_project / "workspace" / "presentation" / "metric-deck"
    # Overwrite draft with an unverified number 99999
    body = "<!-- layout: content -->\n# Revenue Report\n- We achieved 99999 conversions.\n"
    create_presentation_draft(deck_dir, body, title="Metric Analysis")

    report = DocumentValidator().validate_package(deck_dir / "draft.md", generate_previews=False, root=presentation_project)
    assert not report.is_valid
    assert any(i.rule == "deck_unsupported_figure" for i in report.issues)


def test_validation_unsourced_figure_warns_without_source_and_passes_with_source(presentation_project: Path):
    deck_dir = presentation_project / "workspace" / "presentation" / "source-deck"

    # 1. Without Source: line -> warning
    body_unsourced = "<!-- layout: content -->\n# Market Size\n- Global market reached 4500 units.\n"
    create_presentation_draft(deck_dir, body_unsourced, title="Market Size")
    report1 = DocumentValidator().validate_package(deck_dir / "draft.md", generate_previews=False, root=presentation_project)
    assert any(i.rule == "deck_unsourced_figure" for i in report1.issues)

    # 2. With Source: line -> warning eliminated
    body_sourced = "<!-- layout: content -->\n# Market Size\n- Global market reached 4500 units.\n\nSource: Global Analyst Report 2025\n"
    create_presentation_draft(deck_dir, body_sourced, title="Market Size")
    report2 = DocumentValidator().validate_package(deck_dir / "draft.md", generate_previews=False, root=presentation_project)
    assert not any(i.rule == "deck_unsourced_figure" for i in report2.issues)


def test_validation_catches_unknown_layout(presentation_project: Path):
    deck_dir = presentation_project / "workspace" / "presentation" / "bad-layout"
    body = "<!-- layout: holographic-3d -->\n# Title\n- Bullet item\n"
    draft = create_presentation_draft(deck_dir, body)
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=presentation_project)
    assert not report.is_valid
    assert any(i.rule == "deck_unknown_layout" for i in report.issues)


def test_validation_catches_text_overflow(presentation_project: Path):
    deck_dir = presentation_project / "workspace" / "presentation" / "overflow-deck"
    # Exceed capacity with 20 long bullet points
    long_bullets = "\n".join(f"- Strategic objective item {i} with extensive explanatory prose spanning multiple lines." for i in range(25))
    body = f"<!-- layout: content -->\n# Comprehensive Strategic Operations\n{long_bullets}\n"
    draft = create_presentation_draft(deck_dir, body)
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=presentation_project)
    assert not report.is_valid
    assert any(i.rule == "deck_text_overflow" for i in report.issues)


def test_publish_presentation_to_published_presentation(presentation_project: Path):
    deck_dir = presentation_project / "workspace" / "presentation" / "acme-deck"
    body = """<!-- layout: title -->
# Acme Product Launch
Confidential Roadshow

---
<!-- layout: content -->
# Core Capabilities
- Sub-millisecond latency
- Global high availability

Source: Product Whitepaper
"""
    create_presentation_draft(deck_dir, body, title="Acme Product Launch")

    build_res = runner.invoke(app, ["build", str(deck_dir)])
    assert build_res.exit_code == 0, build_res.output

    pub_res = runner.invoke(app, ["publish", str(deck_dir)])
    assert pub_res.exit_code == 0, pub_res.output

    release_dir = presentation_project / "published" / "presentation" / "acme-deck" / "v1"
    assert release_dir.is_dir()
    assert (release_dir / "release.json").is_file()
    assert any(f.name.endswith(".pptx") for f in release_dir.iterdir())
    assert any(f.name.endswith(".pdf") for f in release_dir.iterdir())


def _build_deck(project: Path, slug: str, body: str, **kwargs) -> Path:
    draft_dir = project / "workspace" / "presentation" / slug
    draft = create_presentation_draft(draft_dir, body, **kwargs)
    ir = parse_draft_markdown(draft, root=project)
    output = draft_dir / "draft.pptx"
    result = PptxRenderer().render(ir, output, project / "templates")
    assert result.success, result.error_message
    return output


def _texts(slide) -> str:
    return "\n".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)


def _issues(project: Path, slug: str, body: str, **kwargs):
    draft = create_presentation_draft(project / "workspace" / "presentation" / slug, body, **kwargs)
    return DocumentValidator().validate_package(draft, generate_previews=False, root=project).issues


def _with_material(project: Path, slug: str, material: str) -> None:
    source = project / f"{slug}.txt"
    source.write_text(material, encoding="utf-8")
    assert runner.invoke(app, ["deck", slug, "--topic", "Tema", "--from", str(source)]).exit_code == 0


def test_two_column_markers_fill_each_column_cleanly(presentation_project: Path):
    body = "<!-- layout: two-column -->\n# Compare\n<!-- column -->\n- Left one\n- Left two\n<!-- column -->\n- Right one\n"
    slide = Presentation(str(_build_deck(presentation_project, "cols", body))).slides[0]
    columns = [s.text_frame.text for s in slide.placeholders if s.placeholder_format.idx != 0]
    assert columns == ["Left one\nLeft two", "Right one"]
    assert "<!--" not in _texts(slide)


def test_inline_markdown_becomes_runs(presentation_project: Path):
    body = "# A **bold** title\n- Some **strong** and *soft* [link](https://example.com)\n"
    slide = Presentation(str(_build_deck(presentation_project, "inline", body))).slides[0]
    assert "*" not in _texts(slide) and "](" not in _texts(slide)
    runs = [r for s in slide.placeholders if s.placeholder_format.idx != 0 for r in s.text_frame.paragraphs[0].runs]
    assert any(r.text == "strong" and r.font.bold for r in runs)
    assert any(r.text == "soft" and r.font.italic for r in runs)
    assert any(r.hyperlink.address == "https://example.com" for r in runs)


def test_text_bullets_levels_and_numbers_are_all_kept(presentation_project: Path):
    body = "# Mixed\nIntro line\n- Top\n  - Nested\n1. Counted\n"
    slide = Presentation(str(_build_deck(presentation_project, "mixed", body))).slides[0]
    frame = next(s for s in slide.placeholders if s.placeholder_format.idx != 0).text_frame
    assert [p.text for p in frame.paragraphs] == ["Intro line", "Top", "Nested", "Counted"]
    assert frame.paragraphs[2].level == 1
    xml = [p._p.xml for p in frame.paragraphs]
    assert "buNone" in xml[0] and "buNone" not in xml[1] and "buAutoNum" in xml[3]


def test_source_line_is_shown_on_the_slide(presentation_project: Path):
    slide = Presentation(str(_build_deck(presentation_project, "src", "# T\n- 45 units\n\nSource: Annual Report\n"))).slides[0]
    assert "Fuente: Annual Report" in _texts(slide)


def test_a_note_in_spanish_stays_on_the_slide(presentation_project: Path):
    prs = Presentation(str(_build_deck(presentation_project, "nota", "# T\nNota: visible en la diapositiva\n")))
    assert "Nota: visible" in _texts(prs.slides[0])


def test_empty_placeholders_are_removed(presentation_project: Path):
    slide = Presentation(str(_build_deck(presentation_project, "empty", "<!-- layout: title -->\n# Only title\n"))).slides[0]
    assert len(list(slide.placeholders)) == 1


def test_tall_image_stays_inside_the_slide_with_its_proportions(presentation_project: Path):
    draft_dir = presentation_project / "workspace" / "presentation" / "tall"
    draft_dir.mkdir(parents=True)
    Image.new("RGB", (300, 1200), "navy").save(draft_dir / "tall.png")
    prs = Presentation(str(_build_deck(presentation_project, "tall", "<!-- layout: image -->\n# T\n![Alt text](tall.png)\n")))
    picture = next(s for s in prs.slides[0].shapes if s.shape_type == 13)
    assert picture.top + picture.height <= prs.slide_height
    assert abs(picture.width / picture.height - 0.25) < 0.01
    assert picture._element.nvPicPr.cNvPr.get("descr") == "Alt text"


def test_image_outside_the_project_fails_the_build(presentation_project: Path):
    outside = presentation_project.parent / f"{presentation_project.name}-secret.png"
    Image.new("RGB", (10, 10)).save(outside)
    draft = create_presentation_draft(
        presentation_project / "workspace" / "presentation" / "leak",
        f"<!-- layout: image -->\n# T\n![x](../../../../{outside.name})\n",
    )
    ir = parse_draft_markdown(draft, root=presentation_project)
    result = PptxRenderer().render(ir, draft.parent / "draft.pptx", presentation_project / "templates")
    assert not result.success and "outside the project" in result.error_message


@pytest.mark.parametrize(
    "body",
    [
        "# T\n![a](a.png)\n\n| a | b |\n| - | - |\n| 1 | 2 |\n",
        "<!-- layout: title -->\n# T\n\n| a | b |\n| - | - |\n| 1 | 2 |\n",
        "<!-- layout: image -->\n# T\nNo picture here\n",
        "# T\n![a](a.png)\n![b](b.png)\n",
    ],
)
def test_content_a_layout_cannot_show_is_an_error(presentation_project: Path, body: str):
    draft_dir = presentation_project / "workspace" / "presentation" / "lost"
    draft_dir.mkdir(parents=True)
    for name in ("a.png", "b.png"):
        Image.new("RGB", (10, 10)).save(draft_dir / name)
    assert any(i.rule == "deck_unrendered_content" and i.level == "error" for i in _issues(presentation_project, "lost", body))


def test_overflow_follows_the_real_box_of_the_template(presentation_project: Path):
    body = "# T\n" + "\n".join(f"- Item number {i}" for i in range(6)) + "\n"
    assert not any(i.rule == "deck_text_overflow" for i in _issues(presentation_project, "fits", body))

    tiny = Presentation(str(presentation_project / "templates" / "presentation" / "base.pptx"))
    for layout in tiny.slide_layouts:
        for placeholder in layout.placeholders:
            if placeholder.placeholder_format.idx == 1:
                placeholder.height = 500000
    tiny.save(str(presentation_project / "tiny.pptx"))
    (presentation_project / "profiles").mkdir()
    (presentation_project / "profiles" / "presentation.yaml").write_text("base_pptx: tiny.pptx\n", encoding="utf-8")
    assert any(i.rule == "deck_text_overflow" for i in _issues(presentation_project, "fits", body))


def test_table_overflow_is_detected(presentation_project: Path):
    rows = "\n".join(f"| Row {i} | value |" for i in range(30))
    body = f"# T\n| A | B |\n| - | - |\n{rows}\n"
    assert any(i.rule == "deck_text_overflow" for i in _issues(presentation_project, "table", body))


@pytest.mark.skipif(shutil.which("fc-match") is None, reason="fontconfig is required")
def test_real_font_fits_narrow_text_that_the_estimate_would_overflow(presentation_project: Path):
    # Arial/Liberation Sans "i" is far narrower than the old 0.5em average.
    body = "# T\n" + "\n".join("- " + "i" * 100 for _ in range(12)) + "\n"
    assert not any(i.rule == "deck_text_overflow" for i in _issues(presentation_project, "real-fits", body))


@pytest.mark.skipif(shutil.which("fc-match") is None, reason="fontconfig is required")
def test_real_font_overflows_wide_text_that_the_estimate_would_fit(presentation_project: Path):
    # Arial/Liberation Sans "W" is much wider than the old 0.5em average.
    body = "# T\n" + "\n".join("- " + "W" * 60 for _ in range(12)) + "\n"
    assert any(i.rule == "deck_text_overflow" for i in _issues(presentation_project, "real-wide", body))


def test_missing_font_warns_once_and_falls_back_to_estimation(presentation_project: Path, monkeypatch):
    real_which = shutil.which
    monkeypatch.setattr(
        "docforge.validate.deck.shutil.which",
        lambda name: None if name == "fc-match" else real_which(name),
    )
    issues = _issues(presentation_project, "no-font", "# T\n- Item\n")
    warnings = [i for i in issues if i.rule == "deck_font_unavailable"]
    assert len(warnings) == 1
    assert warnings[0].level == "warning"


def test_potx_template_is_accepted(presentation_project: Path):
    from docforge.renderers.pptx_renderer import _PRESENTATION_TYPE, _TEMPLATE_TYPE
    import zipfile

    base = presentation_project / "templates" / "presentation" / "base.pptx"
    with zipfile.ZipFile(base) as source, zipfile.ZipFile(presentation_project / "brand.potx", "w") as target:
        for item in source.infolist():
            data = source.read(item.filename)
            target.writestr(item, data.replace(_PRESENTATION_TYPE, _TEMPLATE_TYPE) if item.filename == "[Content_Types].xml" else data)
    (presentation_project / "profiles").mkdir()
    (presentation_project / "profiles" / "presentation.yaml").write_text("base_pptx: brand.potx\n", encoding="utf-8")
    assert len(Presentation(str(_build_deck(presentation_project, "potx", "# Template deck\n"))).slides) == 1


def test_missing_base_template_is_an_error(presentation_project: Path):
    (presentation_project / "profiles").mkdir()
    (presentation_project / "profiles" / "presentation.yaml").write_text("base_pptx: nope.pptx\n", encoding="utf-8")
    draft = create_presentation_draft(presentation_project / "workspace" / "presentation" / "nobase", "# T\n")
    ir = parse_draft_markdown(draft, root=presentation_project)
    result = PptxRenderer().render(ir, draft.parent / "draft.pptx", presentation_project / "templates")
    assert not result.success and "nope.pptx" in result.error_message


def test_pdf_never_comes_from_an_old_pptx(presentation_project: Path):
    from pypdf import PdfReader

    deck_dir = presentation_project / "workspace" / "presentation" / "fresh"
    create_presentation_draft(deck_dir, "# Old heading\n")
    assert runner.invoke(app, ["build", str(deck_dir)]).exit_code == 0
    create_presentation_draft(deck_dir, "# New heading\n")
    assert runner.invoke(app, ["build", str(deck_dir), "--formats", "pdf"]).exit_code == 0
    assert "New heading" in PdfReader(str(deck_dir / "draft.pdf")).pages[0].extract_text()


def test_replacing_the_base_template_makes_the_deck_stale(presentation_project: Path):
    import shutil

    deck_dir = presentation_project / "workspace" / "presentation" / "stale"
    create_presentation_draft(deck_dir, "# T\n")
    custom = presentation_project / "brand.pptx"
    shutil.copy2(presentation_project / "templates" / "presentation" / "base.pptx", custom)
    (presentation_project / "profiles").mkdir()
    (presentation_project / "profiles" / "presentation.yaml").write_text("base_pptx: brand.pptx\n", encoding="utf-8")
    assert runner.invoke(app, ["build", str(deck_dir)]).exit_code == 0
    report = DocumentValidator().validate_package(deck_dir / "draft.md", generate_previews=False, root=presentation_project)
    assert not any(i.rule == "stale_artifact" for i in report.issues)
    prs = Presentation(str(custom))
    prs.core_properties.title = "changed"
    prs.save(str(custom))
    report = DocumentValidator().validate_package(deck_dir / "draft.md", generate_previews=False, root=presentation_project)
    assert any(i.rule == "stale_artifact" for i in report.issues)


def test_any_profile_with_pptx_format_builds_slides(presentation_project: Path):
    builtin = (
        Path(__file__).resolve().parent.parent
        / "src"
        / "docforge"
        / "packs"
        / "presentation"
        / "profiles"
        / "presentation.yaml"
    )
    (presentation_project / "profiles").mkdir()
    (presentation_project / "profiles" / "pitch.yaml").write_text(builtin.read_text(encoding="utf-8"), encoding="utf-8")
    deck_dir = presentation_project / "workspace" / "pitch" / "seed"
    deck_dir.mkdir(parents=True)
    (deck_dir / "draft.md").write_text("---\ntitle: 'Seed'\ndoc_type: 'pitch'\n---\n\n# Idea\n", encoding="utf-8")
    result = runner.invoke(app, ["build", str(deck_dir)])
    assert result.exit_code == 0, result.output
    assert (deck_dir / "draft.pptx").is_file() and (deck_dir / "draft.pdf").is_file()


def test_frontmatter_cannot_vouch_for_a_figure(presentation_project: Path):
    _with_material(presentation_project, "vouch", "Solo datos: 100 usuarios.")
    body = "# Resultado\n- Ahorro de 777 euros\n"
    issues = _issues(presentation_project, "vouch", body, title="Ahorro 777")
    assert any(i.rule == "deck_unsupported_figure" and "777" in i.message for i in issues)


def test_figures_in_notes_are_checked_but_paths_markers_and_sources_are_not(presentation_project: Path):
    _with_material(presentation_project, "scope", "Solo datos: 100 usuarios.")
    draft_dir = presentation_project / "workspace" / "presentation" / "scope"
    Image.new("RGB", (10, 10)).save(draft_dir / "chart2024.png")
    clean = "# Resultado\n1. Hay 100 usuarios\n\n![Gráfico](chart2024.png)\n\nSource: Informe 2031\n"
    assert not any(i.rule == "deck_unsupported_figure" for i in _issues(presentation_project, "scope", clean))
    noted = "# Resultado\n- Hay 100 usuarios\n\nNote:\nSubirá a 555 pronto.\n"
    assert any("555" in i.message for i in _issues(presentation_project, "scope", noted) if i.rule == "deck_unsupported_figure")


def test_percent_needs_a_percent_in_the_material(presentation_project: Path):
    _with_material(presentation_project, "pct", "Hay 40 clientes.")
    issues = _issues(presentation_project, "pct", "# Resultado\n- Mejora del 40%\n")
    assert any(i.rule == "deck_unsupported_figure" and "40%" in i.message for i in issues)


def test_previews_describe_only_the_current_slides(presentation_project: Path):
    deck_dir = presentation_project / "workspace" / "presentation" / "shrink"
    create_presentation_draft(deck_dir, "# Uno\n\n---\n# Dos\n")
    assert runner.invoke(app, ["build", str(deck_dir)]).exit_code == 0
    assert runner.invoke(app, ["validate", str(deck_dir)]).exit_code == 0
    assert len(list((deck_dir / "previews").glob("draft_slide-*.png"))) == 2
    create_presentation_draft(deck_dir, "# Uno\n")
    assert runner.invoke(app, ["build", str(deck_dir)]).exit_code == 0
    assert runner.invoke(app, ["validate", str(deck_dir)]).exit_code == 0
    assert len(list((deck_dir / "previews").glob("draft_slide-*.png"))) == 1


def test_scaffold_escapes_the_topic(presentation_project: Path):
    assert runner.invoke(app, ["deck", "quoted", "--topic", 'La "nube" de Acme: 2026']).exit_code == 0
    draft = presentation_project / "workspace" / "presentation" / "quoted" / "draft.md"
    assert parse_draft_markdown(draft, root=presentation_project).frontmatter.topic == 'La "nube" de Acme: 2026'


def test_scaffold_leaves_nothing_behind_on_bad_material(presentation_project: Path):
    good = presentation_project / "good.txt"
    good.write_text("Texto", encoding="utf-8")
    missing = presentation_project / "missing.txt"
    bad = presentation_project / "broken.pdf"
    bad.write_bytes(b"not a pdf")
    for source in (missing, bad):
        result = runner.invoke(app, ["deck", "broken", "--from", str(good), "--from", str(source)])
        assert result.exit_code == 1, result.output
        assert result.exception is None or isinstance(result.exception, SystemExit)
        assert not (presentation_project / "workspace" / "presentation" / "broken").exists()


def test_scaffold_rejects_empty_and_colliding_material(presentation_project: Path):
    empty = presentation_project / "empty.txt"
    empty.write_text("   ", encoding="utf-8")
    assert "--ocr" in " ".join(runner.invoke(app, ["deck", "blank", "--from", str(empty)]).output.split())
    (presentation_project / "a").mkdir()
    (presentation_project / "b").mkdir()
    for folder in ("a", "b"):
        (presentation_project / folder / "same.txt").write_text("Texto", encoding="utf-8")
    result = runner.invoke(
        app, ["deck", "twins", "--from", str(presentation_project / "a" / "same.txt"), "--from", str(presentation_project / "b" / "same.txt")]
    )
    assert result.exit_code == 1 and "Rename" in result.output


def test_table_column_alignment_and_proportional_widths(presentation_project: Path):
    from pptx.enum.text import PP_ALIGN

    draft_dir = presentation_project / "workspace" / "presentation" / "table-align"
    body = (
        "# Summary\n\n"
        "| Service Name Description | Status | Code | Revenue |\n"
        "| :--- | :---: | ---: | --- |\n"
        "| Cloud Infrastructure Migration | Active | 101 | 1.250,50 |\n"
        "| Storage | Idle | 202 | 450,00 |\n"
    )
    draft = create_presentation_draft(draft_dir, body)
    assert runner.invoke(app, ["build", str(draft_dir)]).exit_code == 0

    prs = Presentation(str(draft_dir / "draft.pptx"))
    table = [s.table for s in prs.slides[0].shapes if s.has_table][0]

    # Proportional column widths: col 0 has long text, col 1 and 2 are shorter
    col0_w = table.columns[0].width
    col1_w = table.columns[1].width
    col2_w = table.columns[2].width
    col3_w = table.columns[3].width
    assert col0_w > col1_w
    assert col0_w > col2_w
    assert col0_w != col1_w

    # Row 1 (header or data): check alignments
    # Col 0: :--- -> LEFT
    assert table.cell(1, 0).text_frame.paragraphs[0].alignment == PP_ALIGN.LEFT
    # Col 1: :---: -> CENTER
    assert table.cell(1, 1).text_frame.paragraphs[0].alignment == PP_ALIGN.CENTER
    # Col 2: ---: -> RIGHT
    assert table.cell(1, 2).text_frame.paragraphs[0].alignment == PP_ALIGN.RIGHT
    # Col 3: no alignment specified, but all data cells are numeric (1.250,50 and 450,00) -> RIGHT
    assert table.cell(1, 3).text_frame.paragraphs[0].alignment == PP_ALIGN.RIGHT


def test_native_charts_created_for_bar_column_line_and_pie(presentation_project: Path):
    from pptx.enum.chart import XL_CHART_TYPE

    _with_material(
        presentation_project,
        "charts",
        "Quarterly figures: Q1 100, 15.5, Q2 200, 25.5, 2025: 1200, 1500, Mobile 60%, Desktop 40%.",
    )
    draft_dir = presentation_project / "workspace" / "presentation" / "charts"
    body = (
        "<!-- layout: content -->\n"
        "# Column Chart\n"
        "<!-- chart: column -->\n"
        "| Quarter | Sales | Profit |\n"
        "| :--- | ---: | ---: |\n"
        "| Q1 | 100 | 15.5 |\n"
        "| Q2 | 200 | 25.5 |\n\n"
        "---\n"
        "<!-- layout: content -->\n"
        "# Bar Chart\n"
        "<!-- chart: bar -->\n"
        "| Metric | 2025 |\n"
        "| :--- | ---: |\n"
        "| Cloud | 1.200,00 |\n"
        "| On-Prem | 1,500.00 |\n\n"
        "---\n"
        "<!-- layout: content -->\n"
        "# Line Chart\n"
        "<!-- chart: line -->\n"
        "| Month | Users |\n"
        "| :--- | ---: |\n"
        "| Jan | 100 |\n"
        "| Feb | 200 |\n\n"
        "---\n"
        "<!-- layout: content -->\n"
        "# Pie Chart\n"
        "<!-- chart: pie -->\n"
        "| Device | Share |\n"
        "| :--- | ---: |\n"
        "| Mobile | 60% |\n"
        "| Desktop | 40% |\n"
    )
    draft = create_presentation_draft(draft_dir, body)
    assert runner.invoke(app, ["build", str(draft_dir)]).exit_code == 0
    assert runner.invoke(app, ["validate", str(draft_dir)]).exit_code == 0

    prs = Presentation(str(draft_dir / "draft.pptx"))
    assert len(prs.slides) == 4

    # Slide 0: Column chart
    c0 = [s.chart for s in prs.slides[0].shapes if s.has_chart][0]
    assert c0.chart_type == XL_CHART_TYPE.COLUMN_CLUSTERED
    assert [c.label for c in c0.plots[0].categories] == ["Q1", "Q2"]
    assert len(c0.series) == 2
    assert c0.series[0].name == "Sales"
    assert c0.series[0].values == (100.0, 200.0)
    assert c0.series[1].name == "Profit"
    assert c0.series[1].values == (15.5, 25.5)

    # Slide 1: Bar chart (European and English formatted numbers)
    c1 = [s.chart for s in prs.slides[1].shapes if s.has_chart][0]
    assert c1.chart_type == XL_CHART_TYPE.BAR_CLUSTERED
    assert [c.label for c in c1.plots[0].categories] == ["Cloud", "On-Prem"]
    assert len(c1.series) == 1
    assert c1.series[0].name == "2025"
    assert c1.series[0].values == (1200.0, 1500.0)

    # Slide 2: Line chart
    c2 = [s.chart for s in prs.slides[2].shapes if s.has_chart][0]
    assert c2.chart_type == XL_CHART_TYPE.LINE
    assert [c.label for c in c2.plots[0].categories] == ["Jan", "Feb"]
    assert c2.series[0].values == (100.0, 200.0)

    # Slide 3: Pie chart (percentages)
    c3 = [s.chart for s in prs.slides[3].shapes if s.has_chart][0]
    assert c3.chart_type == XL_CHART_TYPE.PIE
    assert [c.label for c in c3.plots[0].categories] == ["Mobile", "Desktop"]
    assert c3.series[0].values == (60.0, 40.0)


def test_chart_validation_errors(presentation_project: Path):
    _with_material(presentation_project, "chart-err", "Figures: 100, 200.")

    # 1. Unknown chart type
    body_unknown = "# Title\n<!-- chart: doughnut -->\n| A | B |\n| - | - |\n| X | 100 |\n"
    issues = _issues(presentation_project, "chart-unknown", body_unknown)
    assert any(i.rule == "deck_unknown_chart_type" for i in issues)

    # 2. Non-numeric cell in a series
    body_non_num = "# Title\n<!-- chart: bar -->\n| Cat | Val |\n| - | - |\n| X | not_a_num |\n"
    issues = _issues(presentation_project, "chart-nonnum", body_non_num)
    assert any(i.rule == "deck_chart_non_numeric" for i in issues)

    # 3. Pie chart with multiple series
    body_pie_multi = (
        "# Title\n<!-- chart: pie -->\n| Item | S1 | S2 |\n| - | - | - |\n| X | 100 | 200 |\n"
    )
    issues = _issues(presentation_project, "chart-pie-multi", body_pie_multi)
    assert any(i.rule == "deck_chart_pie_multiple_series" for i in issues)

    # 4. Figure in chart unsupported by material
    body_unsupported = (
        "# Title\n<!-- chart: bar -->\n| Item | Val |\n| - | - |\n| X | 99999 |\n"
    )
    issues = _issues(presentation_project, "chart-err", body_unsupported)
    assert any(i.rule == "deck_unsupported_figure" and "99999" in i.message for i in issues)


def test_chart_deterministic_pptx_and_previews(presentation_project: Path):
    import hashlib

    _with_material(presentation_project, "chart-det", "Target: 2025: 500, 2026: 600.")
    deck_dir = presentation_project / "workspace" / "presentation" / "chart-det"
    body = (
        "# Performance\n"
        "<!-- chart: column -->\n"
        "| Year | Revenue |\n"
        "| :--- | ---: |\n"
        "| 2025 | 500 |\n"
        "| 2026 | 600 |\n"
    )
    create_presentation_draft(deck_dir, body)

    # Build twice to test determinism
    assert runner.invoke(app, ["build", str(deck_dir)]).exit_code == 0
    h1 = hashlib.sha256((deck_dir / "draft.pptx").read_bytes()).hexdigest()

    assert runner.invoke(app, ["build", str(deck_dir)]).exit_code == 0
    h2 = hashlib.sha256((deck_dir / "draft.pptx").read_bytes()).hexdigest()
    assert h1 == h2

    # Validate with previews and check generated PNG preview
    assert runner.invoke(app, ["validate", str(deck_dir)]).exit_code == 0
    previews = list((deck_dir / "previews").glob("draft_slide-*.png"))
    assert len(previews) >= 1
    assert (deck_dir / "draft.pdf").is_file()


def test_deck_scaffold_with_and_without_ocr(presentation_project: Path):
    from PIL import ImageDraw, ImageFont

    scanned_pdf = presentation_project / "scanned.pdf"
    img = Image.new("RGB", (1600, 400), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", 48)
    except Exception:
        font = None
    draw.text((100, 150), "ACME SCANNED FINANCIAL REPORT 2026", fill=(0, 0, 0), font=font)
    img.save(str(scanned_pdf), "PDF")

    # Without --ocr: fails with empty material error suggesting deck --ocr
    res_no_ocr = runner.invoke(app, ["deck", "scan-no-ocr", "--from", str(scanned_pdf)])
    assert res_no_ocr.exit_code == 1
    assert "deck --ocr" in res_no_ocr.output
    assert not (presentation_project / "workspace" / "presentation" / "scan-no-ocr").exists()

    # With --ocr: extracts material and records options in manifest.json
    res_ocr = runner.invoke(
        app,
        ["deck", "scan-with-ocr", "--from", str(scanned_pdf), "--ocr", "--ocr-lang", "eng", "--structured"],
    )
    assert res_ocr.exit_code == 0, res_ocr.output
    mat_dir = presentation_project / "workspace" / "presentation" / "scan-with-ocr" / "material"
    extracted_md = mat_dir / "scanned.md"
    assert extracted_md.is_file()
    assert "ACME SCANNED FINANCIAL REPORT" in extracted_md.read_text(encoding="utf-8")

    manifest = json.loads((mat_dir / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest) == 1
    assert manifest[0]["source_name"] == "scanned.pdf"
    assert manifest[0]["ocr"] is True
    assert manifest[0]["ocr_lang"] == "eng"
    assert manifest[0]["structured"] is True


def test_a_section_number_in_a_kicker_is_not_an_unsourced_figure(presentation_project: Path):
    deck_dir = presentation_project / "workspace" / "presentation" / "kicker-deck"
    body = "<!-- layout: content -->\nKicker: 2 · Design\n# Payment runs after the order\n- Acceptance first, payment after.\n"
    create_presentation_draft(deck_dir, body, title="Kicker numbers")
    report = DocumentValidator().validate_package(deck_dir / "draft.md", generate_previews=False, root=presentation_project)
    assert not any(i.rule == "deck_unsourced_figure" for i in report.issues)
