"""Tests for document profiles, the generic template, convert, and plugin registries."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from docforge.cli import app
from docforge.doctor import check_environment
from docforge.ingest.extractors import ExtractorRegistry
from docforge.models.document import DocumentFrontmatter, ValidationReport
from docforge.profiles import get_profile
from docforge.project import find_project_root
from docforge.renderers.base import DraftError, parse_draft_markdown, resolve_template
from docforge.renderers.pdf_renderer import PdfRenderer
from docforge.renderers.registry import RendererRegistry
from docforge.validate.checker import DocumentValidator
from docforge.validate.evidence import EvidenceChecker
from docforge.validate.language import check_language
from docforge.validate.lint import StyleLinter
from support import copy_builtin_templates

REPO_ROOT = Path(__file__).resolve().parents[1]
runner = CliRunner()

GENERIC_BODY = """# Introduction

This report explains the work of the quarter in enough detail for a PDF text layer to be
readable by any parser. It covers the main decisions, the delivery schedule and the
remaining risks without relying on CV or cover-letter checks.

## Details

- The first item records a concrete result.
- The second item records another concrete result.

| Metric | Value |
| --- | --- |
| Uptime | 99% |
"""

CV_BODY = """## Profile

Solution architect delivering reliable integration systems for international teams.

## Experience

### Acme Corp | Solution Architect

January 2020 – Present

- Designed secure APIs for payment services.
- Reviewed designs and coached delivery teams.

## Education

Computer Science degree, Example University, 2015–2019.
"""


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    """A disposable project with the bundled templates and no personal data."""
    root = tmp_path / "project"
    root.mkdir()
    copy_builtin_templates(root / "templates")
    (root / "workspace").mkdir()
    monkeypatch.chdir(root)
    return root


def write_draft(
    root: Path,
    body: str = GENERIC_BODY,
    doc_type: str = "generic",
    directory: str = "doc",
    **frontmatter,
) -> Path:
    folder = root / "workspace" / doc_type / directory
    folder.mkdir(parents=True, exist_ok=True)
    data = {"title": "Example Document", "doc_type": doc_type, "language": "en", **frontmatter}
    path = folder / "draft.md"
    path.write_text(
        "---\n" + yaml.safe_dump(data, allow_unicode=True, sort_keys=False) + "---\n\n" + body,
        encoding="utf-8",
    )
    return path


def write_profile(root: Path, name: str, data: dict) -> Path:
    folder = root / "profiles"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def build(root: Path, directory: Path, *extra: str):
    return runner.invoke(app, ["build", str(directory), *extra])


# Generic documents


def test_generic_markdown_builds_docx_and_pdf_without_optional_checks(project):
    draft = write_draft(project, GENERIC_BODY, doc_type="generic")
    result = build(project, draft.parent)

    assert result.exit_code == 0, result.output
    assert (draft.parent / "draft.docx").is_file()
    assert (draft.parent / "draft.pdf").is_file()

    report = DocumentValidator().validate_package(draft, root=project)
    assert report.is_valid, report.issues
    assert not [
        issue for issue in report.issues
        if issue.rule.startswith(("ats_", "evidence_", "style_", "language_"))
    ]

    ir = parse_draft_markdown(draft, root=project)
    assert ir.profile.name == "generic"
    assert StyleLinter().lint(ir, project).issues == []


def test_default_doc_type_is_generic_and_builds(project):
    draft = write_draft(project, GENERIC_BODY, doc_type="generic")
    draft.write_text(draft.read_text(encoding="utf-8").replace('doc_type: generic\n', ""), encoding="utf-8")

    result = build(project, draft.parent)

    assert result.exit_code == 0, result.output
    assert parse_draft_markdown(draft, root=project).frontmatter.doc_type == "generic"
    assert (draft.parent / "draft.pdf").is_file()


# convert


def test_convert_writes_markdown_beside_the_source_outside_a_project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "notes.txt"
    source.write_text("First paragraph.\n\nSecond paragraph.", encoding="utf-8")

    result = runner.invoke(app, ["convert", str(source)])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "notes.md").read_text(encoding="utf-8") == "First paragraph.\n\nSecond paragraph."


def test_convert_refuses_to_overwrite_without_force(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "notes.txt"
    source.write_text("New content", encoding="utf-8")
    output = tmp_path / "notes.md"
    output.write_text("Old content", encoding="utf-8")

    result = runner.invoke(app, ["convert", str(source)])
    assert result.exit_code == 1
    assert "Refusing to overwrite" in result.output
    assert output.read_text(encoding="utf-8") == "Old content"

    forced = runner.invoke(app, ["convert", str(source), "--force"])
    assert forced.exit_code == 0, forced.output
    assert output.read_text(encoding="utf-8") == "New content"


def test_convert_accepts_an_explicit_output_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "notes.txt"
    source.write_text("Explicit output", encoding="utf-8")
    output = tmp_path / "nested" / "custom.md"

    result = runner.invoke(app, ["convert", str(source), "-o", str(output)])

    assert result.exit_code == 0, result.output
    assert output.read_text(encoding="utf-8") == "Explicit output"


def test_convert_reports_unsupported_and_missing_files_without_traceback(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    unsupported = tmp_path / "data.csv"
    unsupported.write_text("a,b\n1,2\n", encoding="utf-8")

    result = runner.invoke(app, ["convert", str(unsupported)])
    assert result.exit_code == 1
    assert "Unsupported file format" in result.output
    assert "Traceback" not in result.output

    missing = runner.invoke(app, ["convert", str(tmp_path / "missing.pdf")])
    assert missing.exit_code == 1
    assert "File not found" in missing.output
    assert "Traceback" not in missing.output


# Project profiles


def test_project_profile_adds_a_new_document_type(project):
    write_profile(
        project,
        "report",
        {
            "required_frontmatter": ["title", "subtitle"],
            "default_template": "modern",
            "checks": {"ats": False, "evidence": False, "lint": False, "language": False},
        },
    )
    draft = write_draft(
        project,
        GENERIC_BODY,
        doc_type="report",
        subtitle="Acme",
    )

    result = build(project, draft.parent)

    assert result.exit_code == 0, result.output
    ir = parse_draft_markdown(draft, root=project)
    assert ir.profile.name == "report"
    assert (draft.parent / "draft.pdf").is_file()
    assert DocumentValidator().validate_package(draft, root=project).is_valid


def test_project_profile_overrides_a_builtin(project):
    write_profile(
        project,
        "curriculum",
        {"checks": {"ats": False, "evidence": False, "lint": False, "language": False}},
    )
    draft = write_draft(project, CV_BODY, doc_type="curriculum")

    assert build(project, draft.parent).exit_code == 0
    ir = parse_draft_markdown(draft, root=project)
    assert ir.profile.checks.ats is False
    assert get_profile("curriculum", None).checks.ats is True

    report = DocumentValidator().validate_package(draft, root=project)
    assert report.is_valid, report.issues
    assert not [
        issue for issue in report.issues
        if issue.rule.startswith(("ats_", "evidence_", "language_"))
    ]
    assert StyleLinter().lint(ir, project).issues == []


def test_invalid_profile_names_the_file_and_field(project):
    write_profile(project, "proposal", {"bogus_field": True})
    draft = write_draft(project, GENERIC_BODY, doc_type="proposal")

    result = build(project, draft.parent)

    assert result.exit_code == 1
    assert "proposal.yaml" in result.output
    assert "bogus_field" in result.output
    assert "Traceback" not in result.output


def test_invalid_profile_yaml_is_a_clear_error(project):
    folder = project / "profiles"
    folder.mkdir()
    (folder / "proposal.yaml").write_text("sources: [unclosed\n", encoding="utf-8")
    draft = write_draft(project, GENERIC_BODY, doc_type="proposal")

    result = build(project, draft.parent)

    assert result.exit_code == 1
    assert "proposal.yaml" in result.output
    assert "Invalid YAML" in result.output
    assert "Traceback" not in result.output


def test_unknown_doc_type_is_a_clear_error(project):
    draft = write_draft(project, GENERIC_BODY, doc_type="unknown_type")

    result = build(project, draft.parent)

    assert result.exit_code == 1
    assert "Unknown doc_type" in result.output
    assert "unknown_type" in result.output
    assert "curriculum" in result.output
    assert "Traceback" not in result.output


def test_missing_required_frontmatter_field_names_the_file_and_field(project):
    write_profile(project, "proposal", {"required_frontmatter": ["title", "target_company"]})
    draft = write_draft(project, GENERIC_BODY, doc_type="proposal")

    result = build(project, draft.parent)

    assert result.exit_code == 1
    assert "target_company" in result.output
    assert "proposal.yaml" in result.output
    assert "draft.md" in result.output
    assert "Traceback" not in result.output


# Profile check switches


def test_lint_and_language_checks_follow_profile_flags(project):
    style_draft = write_draft(
        project,
        "We leverage synergy to deliver value. " * 12,
        doc_type="curriculum",
        language="en",
        directory="style",
    )
    language_draft = write_draft(
        project,
        "We design reliable integration systems for international teams. " * 12,
        doc_type="curriculum",
        language="es",
        directory="language",
    )
    write_profile(
        project,
        "curriculum",
        {"checks": {"ats": False, "evidence": False, "lint": False, "language": False}},
    )

    style_ir = parse_draft_markdown(style_draft, root=project)
    language_ir = parse_draft_markdown(language_draft, root=project)
    assert StyleLinter().lint(style_ir, project).issues == []
    disabled = ValidationReport(target_path=language_draft, is_valid=True)
    check_language(language_ir, disabled)
    assert disabled.issues == []

    write_profile(
        project,
        "curriculum",
        {"checks": {"ats": False, "evidence": False, "lint": True, "language": True}},
    )
    style_ir = parse_draft_markdown(style_draft, root=project)
    language_ir = parse_draft_markdown(language_draft, root=project)
    assert any(issue.rule == "style_crutch" for issue in StyleLinter().lint(style_ir, project).issues)
    enabled = ValidationReport(target_path=language_draft, is_valid=True)
    check_language(language_ir, enabled)
    assert any(issue.rule == "language_mismatch" for issue in enabled.issues)


def test_ats_and_evidence_checks_follow_profile_flags(project):
    draft = write_draft(project, CV_BODY, doc_type="curriculum")
    assert build(project, draft.parent).exit_code == 0

    write_profile(
        project,
        "curriculum",
        {"checks": {"ats": False, "evidence": False, "lint": False, "language": False}},
    )
    disabled = DocumentValidator().validate_package(draft, root=project)
    assert not [issue for issue in disabled.issues if issue.rule.startswith(("ats_", "evidence_"))]

    write_profile(
        project,
        "curriculum",
        {"checks": {"ats": True, "evidence": True, "lint": False, "language": False}},
    )
    enabled = DocumentValidator().validate_package(draft, root=project)
    assert any(issue.rule == "ats_contact" for issue in enabled.issues)
    assert any(issue.rule == "evidence_unchecked" for issue in enabled.issues)


# Plugins


class FakeEntryPoint:
    def __init__(self, name, loader, value="pkg:object"):
        self.name = name
        self._loader = loader
        self.value = value

    def load(self):
        return self._loader()


def fake_entry_points(monkeypatch, group, entries):
    monkeypatch.setattr("docforge.plugins.metadata.entry_points", lambda: {group: entries})


def test_failing_renderer_plugin_warns_and_keeps_the_cli_working(monkeypatch):
    def broken():
        raise RuntimeError("plugin exploded")

    fake_entry_points(monkeypatch, "docforge.renderers", [FakeEntryPoint("broken", broken)])
    registry = RendererRegistry()

    assert "docx" in registry.supported_formats()
    assert any("broken" in warning and "failed" in warning for warning in registry.warnings)


def test_renderer_plugin_cannot_replace_a_builtin(monkeypatch):
    class FakePdf:
        target_format = "pdf"

        def render(self, *args, **kwargs):
            raise AssertionError("the built-in renderer must win")

    fake_entry_points(monkeypatch, "docforge.renderers", [FakeEntryPoint("fake-pdf", FakePdf)])
    registry = RendererRegistry()

    assert isinstance(registry.get("pdf"), PdfRenderer)
    assert any("collides" in warning and "built-in" in warning for warning in registry.warnings)


def test_good_renderer_plugin_is_loaded_and_listed_by_doctor(monkeypatch):
    class CustomRenderer:
        target_format = "custom"

        def render(self, *args, **kwargs):
            return None

    fake_entry_points(
        monkeypatch,
        "docforge.renderers",
        [FakeEntryPoint("custom-plugin", CustomRenderer)],
    )
    registry = RendererRegistry()

    assert "custom" in registry.supported_formats()
    assert registry.plugins[0]["name"] == "custom-plugin"

    diagnostics = check_environment()
    assert any(entry["name"] == "custom-plugin" for entry in diagnostics["plugins"]["renderers"])
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0, result.output
    assert "custom-plugin" in result.output


def test_extractor_plugin_is_loaded_and_collisions_keep_builtins(monkeypatch):
    class CustomExtractor:
        extensions = [".xyz"]

        def extract(self, path):
            return f"converted {path.name}"

    class PdfExtractor:
        extensions = [".pdf"]

        def extract(self, path):
            raise AssertionError("the built-in extractor must win")

    fake_entry_points(
        monkeypatch,
        "docforge.extractors",
        [
            FakeEntryPoint("custom-extractor", CustomExtractor),
            FakeEntryPoint("pdf-extractor", PdfExtractor),
        ],
    )
    registry = ExtractorRegistry()

    assert ".xyz" in registry.supported_extensions()
    assert registry.extract(Path("sample.xyz")) == "converted sample.xyz"
    assert any("collides" in warning and ".pdf" in warning for warning in registry.warnings)


def test_a_directory_named_profiles_does_not_mark_a_project(tmp_path):
    (tmp_path / "package" / "profiles").mkdir(parents=True)
    assert find_project_root(tmp_path / "package") is None


def _frontmatter(doc_type: str, template: str) -> DocumentFrontmatter:
    return DocumentFrontmatter(title="Jane Doe", doc_type=doc_type, template=template)


def test_a_type_with_its_own_templates_does_not_borrow_generic_ones(tmp_path):
    (tmp_path / "cover_letter").mkdir()
    (tmp_path / "cover_letter" / "modern.html").write_text("x", encoding="utf-8")
    (tmp_path / "generic").mkdir()
    (tmp_path / "generic" / "executive.html").write_text("x", encoding="utf-8")
    with pytest.raises(DraftError):
        resolve_template(_frontmatter("cover_letter", "executive"), tmp_path)
    assert resolve_template(_frontmatter("proposal", "executive"), tmp_path) == tmp_path / "generic" / "executive.html"


def test_disabling_evidence_for_a_cv_is_reported(tmp_path):
    root = tmp_path / "project"
    (root / "profiles").mkdir(parents=True)
    (root / "templates").mkdir()
    (root / "profiles" / "curriculum.yaml").write_text("checks:\n  evidence: false\n", encoding="utf-8")
    directory = root / "workspace" / "curriculum" / "acme"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text("---\ntitle: Jane Doe\ndoc_type: curriculum\n---\n\nDelivered 7 things at Globex.\n", encoding="utf-8")
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=root)
    assert "profile_evidence_disabled" in {issue.rule for issue in report.issues}
