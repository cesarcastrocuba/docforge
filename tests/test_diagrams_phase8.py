"""Tests for the phase 8 C4 notation: legend, captions, boundaries, shapes, warnings."""

from __future__ import annotations

import shutil
from pathlib import Path

import pypdf
from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app
from docforge.renderers.base import markdown_to_html
from docforge.validate.checker import DocumentValidator

TEMPLATES = builtin_templates()
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
runner = CliRunner()


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def clean_container(**overrides) -> str:
    """A c4-container source that raises no notation warning."""
    data = {
        "type": "c4-container",
        "elements": (
            "  - {id: user, kind: person, label: Customer, "
            "description: Opens the app, at: [0, 0]}\n"
            "  - {id: api, kind: container, label: API, technology: Go, "
            "description: Serves requests, at: [1, 0]}\n"
        ),
        "relations": (
            "  - {from: user, to: api, label: Sends requests to, technology: HTTPS}\n"
        ),
    }
    data.update(overrides)
    lines = [f"type: {data['type']}"]
    for key in ("title", "layout", "direction", "legend"):
        if key in data:
            lines.append(f"{key}: {data[key]}")
    lines.append("elements:")
    lines.append(data["elements"].rstrip("\n"))
    if "boundaries" in data:
        lines.append("boundaries:")
        lines.append(data["boundaries"].rstrip("\n"))
    relations = data["relations"].rstrip("\n")
    if relations:
        lines.append("relations:")
        lines.append(relations)
    return "\n".join(lines) + "\n"


# 1. Legend


# 2. Caption


def test_the_html_caption_uses_the_type_prefix():
    html = markdown_to_html("```diagram\n" + fixture("context.yaml") + "```\n")
    assert "<figcaption>System Context diagram: Online banking</figcaption>" in html


# 3. Boundaries


# 4. Container shapes


# 5. Relation technology on its own smaller line


# 6. Notation warnings


def test_notation_warnings_are_not_errors_and_do_not_fail_validation(tmp_path: Path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    draft = root / "workspace" / "generic" / "sample" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: Notation\ndoc_type: generic\n---\n\n```diagram\n"
        + clean_container(
            elements=(
                "  - {id: api, kind: container, label: API, at: [0, 0]}\n"
                "  - {id: db, kind: database, label: DB, at: [1, 0]}\n"
            ),
            relations="  - {from: api, to: db, label: Uses}\n",
        )
        + "```\n",
        encoding="utf-8",
    )
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    diagram_issues = [issue for issue in report.issues if issue.rule.startswith("diagram_")]
    assert diagram_issues
    assert all(issue.level == "warning" for issue in diagram_issues)
    assert not any(
        issue.level == "error" and issue.rule.startswith("diagram_")
        for issue in report.issues
    )


def test_the_cli_check_prints_warnings_but_exits_zero(tmp_path: Path):
    warning_file = tmp_path / "warning.yaml"
    warning_file.write_text(
        clean_container(
            elements="  - {id: api, kind: container, label: API, at: [0, 0]}\n",
            relations="",
        ).replace("relations:\n", ""),
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(warning_file), "--check"])
    assert result.exit_code == 0, result.output
    assert "diagram_missing_description" in result.output

    error_file = tmp_path / "error.yaml"
    error_file.write_text(
        "type: c4-context\nelements:\n"
        "  - {id: a, kind: system, label: A, description: A, at: [0, 0]}\n"
        "relations:\n  - {from: a, to: missing, label: Sends}\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(error_file), "--check"])
    assert result.exit_code == 1
    assert "diagram_unknown_reference" in result.output


def test_a_warning_does_not_stop_the_markdown_conversion():
    yaml = clean_container(
        elements="  - {id: api, kind: container, label: API, at: [0, 0]}\n",
        relations="",
    )
    html = markdown_to_html("```diagram\n" + yaml + "```\n")
    assert '<figure class="diagram"' in html
    assert "Container diagram" in html


def test_the_pdf_keeps_a_tall_diagram_and_its_caption_on_one_page(tmp_path: Path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    draft = root / "workspace" / "generic" / "sample" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: Tall diagram\ndoc_type: generic\n---\n\n# Tall\n\n```diagram\n"
        + fixture("nested-boundaries.yaml")
        + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        app,
        [
            "build",
            str(draft.parent),
            "--templates",
            str(root / "templates"),
            "-f",
            "pdf",
        ],
    )
    assert result.exit_code == 0, result.output
    reader = pypdf.PdfReader(str(draft.with_suffix(".pdf")))
    pages = [page.extract_text() or "" for page in reader.pages]
    caption = "Component diagram: Nested boundaries"
    caption_pages = [index for index, text in enumerate(pages) if caption in text]
    assert caption_pages, pages
    page = pages[caption_pages[0]]
    assert "Operator UI" in page and "App" in page, "the drawing shares the caption's page"
    assert len(caption_pages) == 1, "the caption is not repeated"


# 7. Mermaid boundary kinds
