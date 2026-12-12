"""Brand contracts using fictional content and disposable project directories."""

from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

import pytest
from diagramforge import build_scene, parse_diagram, scene_to_svg
from docx import Document
from jsonschema import Draft202012Validator
from lxml import etree
from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app
from docforge.design import (
    BUILTIN_TOKENS,
    DIRECTORY,
    TokenError,
    Tokens,
    contrast_ratio,
    css_variables,
    current_tokens,
    deep_merge,
    load_tokens,
    resolve_brand_path,
    resolve_tokens,
    using_tokens,
)
from docforge.models.document import DocumentFrontmatter, DocumentIR
from docforge.profiles import get_profile
from docforge.renderers.docx_renderer import DocxRenderer
from docforge.renderers.pdf_renderer import PdfRenderer
from docforge.renderers.pptx_renderer import PptxRenderer

ROOT = Path(__file__).resolve().parents[1]
BUILTIN_TEMPLATES = builtin_templates()
FIXTURES = ROOT / "tests/fixtures/diagrams"
runner = CliRunner()


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "templates").mkdir()
    (tmp_path / "resources").mkdir()
    monkeypatch.chdir(tmp_path)
    return tmp_path


def write_brand(path, patch):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(patch), encoding="utf-8")
    return path


@pytest.fixture
def brand(project):
    return write_brand(
        project / "green.json",
        {
            "color": {
                "heading": {"print": "#14532D"},
                "accent": {"print": "#9A3412"},
                "accent_solid": {"print": "#14532D"},
            },
            "type": {
                "docx_display_family": "DejaVu Sans",
                "pptx_family": "DejaVu Sans",
            },
            "diagram": {
                "classic": {"container": {"fill": "#14532D", "stroke": "#14532D"}},
                "outline": {"container": {"stroke": "#14532D", "text": "#14532D"}},
            },
        },
    )


def ir_for(brand, domain="generic"):
    source = (FIXTURES / "container.yaml").read_text()
    body = (
        "# Example heading\n\nA fictional report with enough words for rendering a branded document.\n\n## Example section\n\n```diagram\n"
        + source
        + "```\n"
    )
    return DocumentIR(
        frontmatter=DocumentFrontmatter(
            title="Example organization",
            doc_type=domain,
            language="en",
            brand=str(brand),
        ),
        markdown_content=body,
        profile=get_profile(domain),
    )


def test_builtin_schema_and_known_wcag_values():
    tokens = load_tokens()
    assert isinstance(tokens, Tokens)
    schema = json.loads((DIRECTORY / "tokens.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(tokens.model_dump(exclude_none=True))
    assert contrast_ratio("#000000", "#FFFFFF") == 21
    assert contrast_ratio("#FFFFFF", "#FFFFFF") == 1
    assert tokens.color_value("heading") == "#1D2A2C"


def test_every_schema_error_is_reported(project):
    path = write_brand(
        project / "invalid.json",
        {
            "type": {"body_size_pt": -1},
            "color": {"text": {"print": "red"}},
            "unknown": True,
        },
    )
    with pytest.raises(TokenError) as caught:
        load_tokens(path)
    assert len(caught.value.errors) == 3
    assert any("body_size_pt" in e for e in caught.value.errors)
    assert any("color.text.print" in e for e in caught.value.errors)


def test_role_and_contrast_errors_are_independent(project):
    path = write_brand(
        project / "invalid.json",
        {
            "contrast": [
                {
                    "foreground": "missing",
                    "background": "canvas",
                    "scheme": "print",
                    "minimum": 4.5,
                },
                {
                    "foreground": "canvas",
                    "background": "canvas",
                    "scheme": "print",
                    "minimum": 4.5,
                },
                {
                    "foreground": "text",
                    "background": "canvas",
                    "scheme": "dark",
                    "minimum": 4.5,
                },
            ]
        },
    )
    with pytest.raises(TokenError) as caught:
        load_tokens(path)
    assert any("unknown color role missing" in e for e in caught.value.errors)
    assert any("is 1.00:1" in e for e in caught.value.errors)
    assert any("has no dark scheme" in e for e in caught.value.errors)


@pytest.mark.parametrize("text", ["[]", "{", "null"])
def test_invalid_json_is_actionable(project, text):
    path = project / "invalid.json"
    path.write_text(text)
    with pytest.raises(TokenError):
        load_tokens(path)


def test_partial_brand_deep_merges_without_mutating_defaults(brand):
    tokens = load_tokens(brand)
    assert tokens.color["heading"].light == "#1D2A2C"
    assert tokens.color["heading"].print == "#14532D"
    assert tokens.diagram["classic"]["container"]["text"] == "#FFFFFF"
    assert load_tokens().color_value("heading") == "#1D2A2C"
    base = {"nested": {"left": 1, "right": 2}}
    assert deep_merge(base, {"nested": {"left": 3}}) == {
        "nested": {"left": 3, "right": 2}
    }
    assert base["nested"]["left"] == 1


def test_resolution_order_and_relative_frontmatter(project, brand):
    draft = project / "workspace/generic/example/draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text("Example")
    assert resolve_brand_path(root=project) is None
    assert resolve_tokens(root=project).color_value("heading") == "#1D2A2C"
    project_brand = project / "resources/brand/tokens.json"
    shutil.copyfile(brand, write_brand(project_brand, {}))
    assert resolve_tokens(root=project).color_value("heading") == "#14532D"
    explicit = write_brand(
        project / "other.json", {"color": {"heading": {"print": "#312E81"}}}
    )
    fm = DocumentFrontmatter(title="Example", brand="other.json")
    assert resolve_brand_path(fm, draft=draft) == explicit
    assert resolve_tokens(fm, draft=draft).color_value("heading") == "#312E81"
    explicit.unlink()
    with pytest.raises(TokenError):
        resolve_tokens(fm, root=project)


def test_scoped_tokens_never_leak_between_documents(brand):
    original = current_tokens().color_value("heading")
    with pytest.raises(RuntimeError):
        with using_tokens(load_tokens(brand)):
            assert current_tokens().color_value("heading") == "#14532D"
            raise RuntimeError("Fictional failed build")
    assert current_tokens().color_value("heading") == original


def test_default_diagram_is_byte_identical_to_golden():
    diagram = parse_diagram((FIXTURES / "container.yaml").read_text())
    assert (
        scene_to_svg(build_scene(diagram))
        == (FIXTURES / "golden/container.svg").read_text()
    )
    assert scene_to_svg(build_scene(diagram, style="outline"))


def test_custom_brand_changes_both_diagram_themes(brand):
    diagram = parse_diagram((FIXTURES / "container.yaml").read_text())
    with using_tokens(load_tokens(brand)):
        classic = build_scene(diagram)
        outline = build_scene(diagram, style="outline")
    assert any(b.kind == "container" and b.fill == "#14532D" for b in classic.boxes)
    assert any(b.kind == "container" and b.stroke == "#14532D" for b in outline.boxes)
    assert "#14532D" in scene_to_svg(classic)


def test_templates_have_no_hex_literals_and_css_is_generated(brand):
    for template in (BUILTIN_TEMPLATES).glob("*/*.html"):
        text = template.read_text()
        assert not re.search(r"#[0-9A-Fa-f]{6}\b", text), template
        assert "{{ brand_css | safe }}" in text
    assert "--df-heading: #14532D;" in css_variables(load_tokens(brand))


def test_docx_heading_and_font_use_brand(brand, project):
    output = project / "sample.docx"
    result = DocxRenderer().render(ir_for(brand), output, BUILTIN_TEMPLATES)
    assert result.success, result.error_message
    document = Document(output)
    heading = document.styles["Heading 1"]
    assert str(heading.font.color.rgb) == "14532D"
    assert heading.font.name == "DejaVu Sans"


def test_pptx_theme_uses_brand_and_keeps_all_accents_token_owned(brand, project):
    output = project / "sample.pptx"
    result = PptxRenderer().render(
        ir_for(brand, "presentation"), output, BUILTIN_TEMPLATES
    )
    assert result.success, result.error_message
    with zipfile.ZipFile(output) as archive:
        theme = etree.fromstring(archive.read("ppt/theme/theme1.xml"))
    ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
    assert theme.xpath("string(.//a:accent1/a:srgbClr/@val)", namespaces=ns) == "9A3412"
    assert theme.xpath(
        "string(.//a:accent2/a:srgbClr/@val)", namespaces=ns
    ) == load_tokens().color_value("pptx_accent2").lstrip("#")
    assert (
        theme.xpath("string(.//a:majorFont/a:latin/@typeface)", namespaces=ns)
        == "DejaVu Sans"
    )


def test_pdf_receives_branded_css_and_diagram(brand, project, monkeypatch):
    import weasyprint

    original = weasyprint.HTML
    captured = []

    def recording(*args, **kwargs):
        captured.append(kwargs.get("string", ""))
        return original(*args, **kwargs)

    monkeypatch.setattr(weasyprint, "HTML", recording)
    result = PdfRenderer().render(
        ir_for(brand), project / "sample.pdf", BUILTIN_TEMPLATES
    )
    assert result.success, result.error_message
    assert "--df-heading: #14532D;" in captured[0]
    assert 'fill="#14532D"' in captured[0]
    assert current_tokens().color_value("heading") == "#1D2A2C"


def test_brand_check_and_init_codes(project):
    assert runner.invoke(app, ["brand", "check"]).exit_code == 0
    invalid = write_brand(
        project / "invalid.json", {"color": {"text": {"print": "#FFFFFF"}}}
    )
    result = runner.invoke(app, ["brand", "check", str(invalid)])
    assert result.exit_code == 1 and "minimum" in result.output
    assert runner.invoke(app, ["brand", "init"]).exit_code == 0
    target = project / "resources/brand/tokens.json"
    assert target.read_bytes() == BUILTIN_TOKENS.read_bytes()
    assert runner.invoke(app, ["brand", "init"]).exit_code == 1


def test_brand_preview_outputs_all_formats_and_errors(project, brand):
    out = project / "preview"
    result = runner.invoke(app, ["brand", "preview", str(brand), "--out", str(out)])
    assert result.exit_code == 0, result.output
    assert {p.name for p in out.iterdir()} >= {
        "swatches.html",
        "swatches.pdf",
        "sample.docx",
        "sample.pptx",
        "classic.svg",
        "outline.svg",
        "tokens.json",
    }
    assert "--df-heading: #14532D;" in (out / "swatches.html").read_text()
    assert "#14532D" in (out / "classic.svg").read_text()
    assert (
        runner.invoke(
            app, ["brand", "preview", "absent.json", "--out", str(out)]
        ).exit_code
        == 1
    )


def test_brand_input_changes_and_creation_make_build_stale(project, brand):
    from docforge.build_state import artifact_problems, record_build

    draft = project / "draft.md"
    draft.write_text("---\ntitle: Example\ndoc_type: generic\n---\n\nFictional body\n")
    output = project / "draft.txt"
    output.write_text("Example")
    record_build(draft, project, ["txt"], None, root=project)
    assert not artifact_problems(draft, project, root=project, formats=["txt"])
    shutil.copyfile(brand, write_brand(project / "resources/brand/tokens.json", {}))
    problems = artifact_problems(draft, project, root=project, formats=["txt"])
    assert any("resources/brand/tokens.json" in p["message"] for p in problems)


def test_outline_kind_fill_and_person_heads_follow_tokens(project):
    path = write_brand(
        project / "heads.json",
        {"diagram": {"outline": {"person": {"fill": "#FFF7ED"}}}},
    )
    diagram = parse_diagram((FIXTURES / "container.yaml").read_text())
    with using_tokens(load_tokens(path)):
        scene = build_scene(diagram, style="outline")
    assert any(b.kind == "person" and b.fill == "#FFF7ED" for b in scene.boxes)
    assert scene.circles and all(c.fill == "#FFF7ED" for c in scene.circles)


def test_brand_metrics_and_font_changes_reach_office_and_css(project):
    path = write_brand(
        project / "metrics.json",
        {
            "type": {
                "text_family": "DejaVu Sans",
                "docx_text_family": "DejaVu Sans",
                "docx_display_family": "DejaVu Sans",
                "body_size_pt": 12,
                "heading_scale": [18, 15, 12],
                "line_height": 1.6,
            },
            "space": {
                "page_margin_mm": 22,
                "paragraph_after_pt": 8,
                "section_gap_pt": 16,
            },
        },
    )
    from docforge.design import css_overrides

    tokens = load_tokens(path)
    assert "@page {margin: 22mm;}" in css_overrides(tokens)
    output = project / "metrics.docx"
    result = DocxRenderer().render(ir_for(path), output, BUILTIN_TEMPLATES)
    assert result.success, result.error_message
    doc = Document(output)
    assert doc.sections[0].left_margin.mm == pytest.approx(22, abs=0.02)
    assert doc.styles["Heading 1"].font.size.pt == 15
    deck = project / "metrics.pptx"
    result = PptxRenderer().render(
        ir_for(path, "presentation"), deck, BUILTIN_TEMPLATES
    )
    assert result.success, result.error_message
    with zipfile.ZipFile(deck) as archive:
        theme = etree.fromstring(archive.read("ppt/theme/theme1.xml"))
        master = etree.fromstring(archive.read("ppt/slideMasters/slideMaster1.xml"))
    ns = {
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
        "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    }
    assert (
        theme.xpath("string(.//a:minorFont/a:latin/@typeface)", namespaces=ns)
        == "DejaVu Sans"
    )
    assert (
        master.xpath("string(.//p:bodyStyle/a:lvl1pPr/a:defRPr/@sz)", namespaces=ns)
        == "2526"  # 20 pt scaled by the brand's 12 pt over the platform's 9.5 pt body
    )


def test_standalone_diagram_command_resolves_project_and_document_brand(project, brand):
    write_brand(project / "resources/brand/tokens.json", json.loads(brand.read_text()))
    yaml_source = project / "diagram.yaml"
    shutil.copyfile(FIXTURES / "container.yaml", yaml_source)
    result = runner.invoke(app, ["diagram", str(yaml_source)])
    assert result.exit_code == 0, result.output
    assert 'fill="#14532D"' in yaml_source.with_suffix(".svg").read_text()
    write_brand(
        project / "orange.json",
        {"diagram": {"classic": {"container": {"fill": "#9A3412"}}}},
    )
    draft = project / "draft.md"
    draft.write_text(
        "---\ntitle: Example\ndoc_type: generic\nbrand: orange.json\n---\n\n```diagram\n"
        + yaml_source.read_text()
        + "```\n"
    )
    result = runner.invoke(app, ["diagram", str(draft)])
    assert result.exit_code == 0, result.output
    assert 'fill="#9A3412"' in (project / "previews/draft-diagram-1.svg").read_text()
    assert current_tokens().color_value("heading") == "#1D2A2C"
