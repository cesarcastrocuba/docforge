"""Tests for diagram parsing, validation, layout, SVG, integration and the CLI."""

from __future__ import annotations

import shutil
from pathlib import Path

import docx
import pypdf
import pytest
from diagramforge import (
    strip_diagram_blocks,
)
from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app
from docforge.renderers.base import DraftError, markdown_to_html
from docforge.validate.checker import DocumentValidator
from docforge.validate.prose import iter_lines

TEMPLATES = builtin_templates()
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
runner = CliRunner()


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    """A disposable DocForge project, with no fixtures from workspace/ or resources/."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    return root


def place_draft(project: Path, domain: str, fixture_name: str) -> Path:
    directory = project / "workspace" / domain / "sample"
    directory.mkdir(parents=True, exist_ok=True)
    draft = directory / "draft.md"
    draft.write_text(fixture(fixture_name), encoding="utf-8")
    return draft


# Parsing


# Validation rules


# Layout


# SVG


# Markdown and checks


def test_markdown_to_html_replaces_a_diagram_with_a_figure():
    html = markdown_to_html("before\n\n```diagram\n" + fixture("context.yaml") + "```\n")
    assert '<figure class="diagram"' in html
    assert "<svg" in html
    assert "<figcaption>System Context diagram: Online banking</figcaption>" in html
    assert "Bank customer" in html


def test_invalid_diagram_fails_the_markdown_conversion():
    with pytest.raises(DraftError) as error:
        markdown_to_html("```diagram\n" + fixture("bad-reference.yaml") + "```\n")
    assert "Diagram 1 (line 1)" in str(error.value)
    assert "missing" in str(error.value)


def test_strip_diagram_blocks_removes_yaml_but_keeps_prose_line_count():
    markdown = fixture("generic.md")
    stripped = strip_diagram_blocks(markdown)
    assert "c4-container" not in stripped
    assert "Online shopper" not in stripped
    assert "The API prices each order payment" in stripped
    assert stripped.count("\n") == markdown.count("\n")
    assert "c4-container" not in "\n".join(line.text for line in iter_lines(markdown))


def test_placeholders_inside_a_diagram_are_still_errors(project: Path):
    draft = project / "workspace" / "generic" / "sample" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: Placeholder\ndoc_type: generic\n---\n\n"
        "```diagram\ntype: c4-context\nelements:\n"
        "  - id: api\n    kind: system\n    label: \"{{NAME}}\"\n    at: [0, 0]\n```\n",
        encoding="utf-8",
    )
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    assert "unresolved_placeholders" in {issue.rule for issue in report.issues}


# Integration


def test_generic_draft_builds_pdf_and_docx_with_a_diagram(project: Path):
    draft = place_draft(project, "generic", "generic.md")
    result = runner.invoke(
        app, ["build", str(draft.parent), "--templates", str(project / "templates")]
    )
    assert result.exit_code == 0, result.output
    assert "diagram_docx_pending" not in result.output

    text = "".join(
        page.extract_text() or "" for page in pypdf.PdfReader(str(draft.with_suffix(".pdf"))).pages
    )
    for label in ("Online shopper", "Payments API", "Transactions DB", "Payments platform"):
        assert label in text

    document = docx.Document(str(draft.with_suffix(".docx")))
    assert not any(p.text.startswith("[Diagram:") for p in document.paragraphs)
    assert len(document.element.body.xpath(".//w:drawing")) == 1


def test_proposal_draft_builds_pdf_with_a_diagram(project: Path):
    draft = place_draft(project, "proposal", "proposal.md")
    result = runner.invoke(
        app,
        ["build", str(draft.parent), "--templates", str(project / "templates"), "-f", "pdf"],
    )
    assert result.exit_code == 0, result.output
    text = "".join(
        page.extract_text() or "" for page in pypdf.PdfReader(str(draft.with_suffix(".pdf"))).pages
    )
    assert "Online shopper" in text
    assert "Payments platform" in text


def test_validate_reports_a_broken_diagram(project: Path):
    draft = place_draft(project, "generic", "broken.md")
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    assert not report.is_valid
    issue = next(issue for issue in report.issues if issue.rule == "diagram_unknown_reference")
    assert issue.message.startswith("Diagram 1 (line ")
    assert "missing" in issue.message


def test_evidence_sees_technology_that_only_appears_in_a_diagram(project: Path):
    (project / "resources" / "curriculum").mkdir(parents=True)
    shutil.copyfile(FIXTURES / "profile.md", project / "resources" / "curriculum" / "profile.md")
    draft = place_draft(project, "curriculum", "evidence.md")
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    issue = next(issue for issue in report.issues if issue.rule == "evidence_name")
    assert "Kafka" in issue.message


def test_validate_warns_when_the_diagram_is_too_wide(project: Path):
    # Four columns fit on a landscape page since phase 7, so the warning now
    # needs a diagram that is too wide even there.
    draft = project / "workspace" / "generic" / "seven" / "draft.md"
    draft.parent.mkdir(parents=True)
    elements = "\n".join(
        f"  - id: c{index}\n    kind: system\n    label: Column {index}\n    at: [0, {index}]"
        for index in range(7)
    )
    draft.write_text(
        "---\ntitle: Seven columns\ndoc_type: generic\n---\n\n"
        "```diagram\ntype: c4-context\nelements:\n" + elements + "\n```\n",
        encoding="utf-8",
    )
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    warning = next(issue for issue in report.issues if issue.rule == "diagram_too_wide")
    assert warning.level == "warning"
    assert "at most 4 columns" in warning.message
    assert "landscape" in warning.message


def test_validate_does_not_warn_for_a_three_column_diagram(project: Path):
    draft = project / "workspace" / "generic" / "three" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: Three columns\ndoc_type: generic\n---\n\n"
        "```diagram\ntype: c4-context\nelements:\n"
        "  - id: a\n    kind: system\n    label: Alpha\n    at: [0, 0]\n"
        "  - id: b\n    kind: system\n    label: Beta\n    at: [0, 1]\n"
        "  - id: c\n    kind: system\n    label: Gamma\n    at: [0, 2]\n```\n",
        encoding="utf-8",
    )
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    assert "diagram_too_wide" not in {issue.rule for issue in report.issues}


# CLI


def test_diagram_command_writes_svg_files(tmp_path: Path):
    output = tmp_path / "svg"
    result = runner.invoke(app, ["diagram", str(FIXTURES / "generic.md"), "-o", str(output)])
    assert result.exit_code == 0, result.output
    written = output / "generic-diagram-1.svg"
    assert written.is_file()
    assert "<svg" in written.read_text(encoding="utf-8")


def test_diagram_command_accepts_a_yaml_file(tmp_path: Path):
    output = tmp_path / "svg"
    result = runner.invoke(app, ["diagram", str(FIXTURES / "container.yaml"), "-o", str(output)])
    assert result.exit_code == 0, result.output
    assert (output / "container.svg").is_file()


def test_diagram_check_exits_one_on_a_bad_file(tmp_path: Path):
    output = tmp_path / "svg"
    result = runner.invoke(
        app, ["diagram", str(FIXTURES / "bad-reference.yaml"), "-o", str(output), "--check"]
    )
    assert result.exit_code == 1
    assert "diagram_unknown_reference" in result.output
    assert not output.exists()
