"""Tests for the phase 3 usability commands: new, release, status and root discovery."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from docforge.cli import app
from docforge.publish.manager import ReleaseManager
from docforge.renderers.base import parse_draft_markdown
from docforge.validate.checker import DocumentValidator

from support import builtin_templates

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = builtin_templates()
runner = CliRunner()

VALID_CV_BODY = """## Profile

Solution architect delivering reliable integration systems for international teams.

## Experience

### Acme Corp | Solution Architect

January 2020 – Present

- Designed secure APIs for payment services.
- Reviewed designs and coached delivery teams.

## Education

Computer Science degree, Example University, 2015–2019.
"""

VALID_LETTER_BODY = """Dear Hiring Team,

I design reliable integration systems for international teams, and I would like to bring that experience to Acme Corp as a Solution Architect.

In my current role I design secure APIs for payment services and review designs with delivery teams across Europe. I would welcome the chance to discuss the role.
"""

CONTACT = {
    "name": "Jane Doe",
    "email": "jane.doe@example.com",
    "phone": "+34 600 000 000",
    "location": "Madrid, Spain (Remote)",
    "linkedin": "linkedin.com/in/janedoe",
    "github": "github.com/janedoe",
}


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    """A disposable DocForge project with fictional contact details."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "resources").mkdir()
    (root / "workspace").mkdir()
    (root / "published").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    (root / "resources" / "contact.yaml").write_text(
        yaml.safe_dump(CONTACT, sort_keys=False), encoding="utf-8"
    )
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def no_docx_page_check(monkeypatch):
    """Skip the slow LibreOffice conversion; page limits are not what these tests cover."""
    monkeypatch.setattr(DocumentValidator, "_count_docx_pages", lambda self, path, soffice: 1)


def invoke(*args: str):
    return runner.invoke(app, list(args))


def create_application(root: Path, slug: str = "acme", language: str = "en"):
    result = invoke(
        "new", slug, "--company", "Acme Corp", "--role", "Solution Architect", "--lang", language
    )
    assert result.exit_code == 0, result.output
    return (
        root / "workspace" / "curriculum" / slug / "draft.md",
        root / "workspace" / "cover_letter" / slug / "draft.md",
    )


def replace_body(draft: Path, body: str) -> None:
    """Replace everything after the frontmatter, keeping the generated metadata."""
    text = draft.read_text(encoding="utf-8")
    _, frontmatter, _ = text.split("---", 2)
    draft.write_text(f"---{frontmatter}---\n\n{body}", encoding="utf-8")


def make_releasable(root: Path) -> tuple[Path, Path]:
    cv, letter = create_application(root)
    replace_body(cv, VALID_CV_BODY)
    replace_body(letter, VALID_LETTER_BODY)
    return cv, letter


# new


def test_new_creates_both_drafts_with_full_frontmatter(project):
    cv, letter = create_application(project)

    assert cv.is_file() and letter.is_file()
    cv_ir = parse_draft_markdown(cv)
    letter_ir = parse_draft_markdown(letter)

    assert cv_ir.frontmatter.doc_type == "curriculum"
    assert cv_ir.frontmatter.title == "Jane Doe"
    assert cv_ir.frontmatter.subtitle == "Solution Architect"
    assert cv_ir.frontmatter.author == "Jane Doe"
    assert cv_ir.frontmatter.language == "en"
    assert cv_ir.frontmatter.template == "modern"
    assert cv_ir.frontmatter.target_company == "Acme Corp"
    assert cv_ir.frontmatter.target_role == "Solution Architect"
    assert cv_ir.frontmatter.max_pages == 2
    assert cv_ir.frontmatter.contact["email"] == CONTACT["email"]
    assert cv_ir.frontmatter.contact["phone"] == CONTACT["phone"]
    assert cv_ir.frontmatter.contact["linkedin"] == CONTACT["linkedin"]
    assert "name" not in cv_ir.frontmatter.contact

    assert letter_ir.frontmatter.doc_type == "cover_letter"
    assert letter_ir.frontmatter.max_pages == 1

    assert "[TODO" in cv.read_text(encoding="utf-8")
    assert "[TODO" in letter.read_text(encoding="utf-8")


def test_new_placeholders_are_reported_as_pending_by_validate(project):
    cv, _ = create_application(project)
    report = DocumentValidator().validate_package(cv, generate_previews=False)
    assert report.is_valid is False
    assert any(issue.rule == "unresolved_placeholders" for issue in report.issues)


def test_new_spanish_drafts_use_spanish_placeholders(project):
    cv, letter = create_application(project, language="es")
    assert parse_draft_markdown(cv).frontmatter.language == "es"
    assert "## Perfil Profesional" in cv.read_text(encoding="utf-8")
    assert "Estimado equipo de Acme Corp" in letter.read_text(encoding="utf-8")


def test_new_refuses_to_overwrite_any_existing_draft(project):
    cv = project / "workspace" / "curriculum" / "acme" / "draft.md"
    cv.parent.mkdir(parents=True)
    cv.write_text("original content", encoding="utf-8")

    result = invoke(
        "new", "acme", "--company", "Acme Corp", "--role", "Solution Architect", "--lang", "en"
    )
    assert result.exit_code == 1
    assert "overwrite" in result.output.lower()
    assert cv.read_text(encoding="utf-8") == "original content"
    assert not (project / "workspace" / "cover_letter" / "acme" / "draft.md").exists()


def test_new_explains_missing_contact_file(project):
    (project / "resources" / "contact.yaml").unlink()
    result = invoke(
        "new", "acme", "--company", "Acme Corp", "--role", "Solution Architect", "--lang", "en"
    )
    assert result.exit_code == 1
    assert "contact.yaml" in result.output
    for field in ("name", "email", "phone"):
        assert field in result.output
    assert "Traceback" not in result.output
    assert not (project / "workspace" / "curriculum" / "acme").exists()


def test_new_reports_missing_contact_fields(project):
    (project / "resources" / "contact.yaml").write_text("name: Jane Doe\n", encoding="utf-8")
    result = invoke(
        "new", "acme", "--company", "Acme Corp", "--role", "Solution Architect", "--lang", "en"
    )
    assert result.exit_code == 1
    assert "email" in result.output and "phone" in result.output
    assert "Traceback" not in result.output


@pytest.mark.parametrize("slug", ["../escape", "bad/slug", ".hidden", ".."])
def test_new_rejects_unsafe_slugs(project, slug):
    result = invoke(
        "new", slug, "--company", "Acme Corp", "--role", "Solution Architect", "--lang", "en"
    )
    assert result.exit_code == 1
    assert "slug" in result.output.lower()


def test_contact_example_contains_fictional_required_fields():
    example = REPO_ROOT / "resources" / "contact.example.yaml"
    data = yaml.safe_load(example.read_text(encoding="utf-8"))
    assert {"name", "email", "phone"} <= set(data)
    assert data["email"].endswith("@example.com")


# release


def test_release_publishes_both_documents(project, no_docx_page_check):
    make_releasable(project)
    result = invoke("release", "acme", "--notes", "Tailored release")

    assert result.exit_code == 0, result.output
    cv_release = project / "published" / "curriculum" / "acme" / "v1"
    letter_release = project / "published" / "cover_letter" / "acme" / "v1"
    assert cv_release.is_dir() and letter_release.is_dir()
    assert (cv_release / "Jane_Doe_CV_Acme_Corp.pdf").exists()
    assert (cv_release / "Jane_Doe_CV_Acme_Corp.docx").exists()
    assert (letter_release / "Jane_Doe_Cover_Letter_Acme_Corp.pdf").exists()

    meta = json.loads((cv_release / "release.json").read_text(encoding="utf-8"))
    assert meta["notes"] == "Tailored release"


def test_release_publishes_nothing_when_one_document_fails(project, no_docx_page_check):
    cv, letter = create_application(project)
    replace_body(cv, VALID_CV_BODY)  # the letter keeps its [TODO] markers

    result = invoke("release", "acme")
    assert result.exit_code == 1
    assert "unresolved_placeholders" in result.output
    assert not (project / "published" / "curriculum" / "acme").exists()
    assert not (project / "published" / "cover_letter" / "acme").exists()


def test_release_checks_duplicates_for_both_documents_before_publishing(project, no_docx_page_check):
    cv, _ = make_releasable(project)
    assert invoke("release", "acme").exit_code == 0

    # Only the CV changes: the cover letter is still identical to v1.
    cv.write_text(cv.read_text(encoding="utf-8") + "\nOne more line.\n", encoding="utf-8")
    result = invoke("release", "acme")

    assert result.exit_code == 1
    assert "identical to v1" in result.output
    assert not (project / "published" / "curriculum" / "acme" / "v2").exists()
    assert not (project / "published" / "cover_letter" / "acme" / "v2").exists()


def test_release_force_publishes_both_and_records_notes(project, no_docx_page_check):
    make_releasable(project)
    assert invoke("release", "acme").exit_code == 0

    result = invoke("release", "acme", "--force", "--notes", "Forced republication")
    assert result.exit_code == 0, result.output
    for domain in ("curriculum", "cover_letter"):
        release = project / "published" / domain / "acme" / "v2"
        assert release.is_dir()
        assert json.loads((release / "release.json").read_text(encoding="utf-8"))["notes"] == (
            "Forced republication"
        )


def test_release_requires_both_drafts(project):
    cv = project / "workspace" / "curriculum" / "acme" / "draft.md"
    cv.parent.mkdir(parents=True)
    cv.write_text("---\ntitle: Jane Doe\ndoc_type: curriculum\n---\n\nBody.\n", encoding="utf-8")

    result = invoke("release", "acme")
    assert result.exit_code == 1
    assert "missing draft" in result.output.lower()
    assert "cover_letter" in result.output
    assert not (project / "published" / "curriculum").exists()


def test_release_aborts_when_a_build_fails(project, no_docx_page_check):
    cv, letter = create_application(project)
    replace_body(letter, VALID_LETTER_BODY)
    # A template that does not exist fails the build before validation or publishing.
    cv.write_text(
        cv.read_text(encoding="utf-8").replace('template: modern', 'template: missing-theme'),
        encoding="utf-8",
    )

    result = invoke("release", "acme")
    assert result.exit_code == 1
    assert "missing-theme" in result.output
    assert not (project / "published" / "curriculum" / "acme").exists()
    assert not (project / "published" / "cover_letter" / "acme").exists()


def test_release_rolls_back_the_first_publish_when_the_second_fails(
    project, no_docx_page_check, monkeypatch
):
    make_releasable(project)
    real_publish = ReleaseManager.publish_release
    calls = {"count": 0}

    def flaky_publish(self, *args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 2:
            raise OSError("simulated write failure")
        return real_publish(self, *args, **kwargs)

    monkeypatch.setattr(ReleaseManager, "publish_release", flaky_publish)
    result = invoke("release", "acme")

    assert result.exit_code == 1
    assert "rolled back" in result.output.lower()
    assert not (project / "published" / "curriculum" / "acme" / "v1").exists()
    assert not (project / "published" / "cover_letter" / "acme" / "v1").exists()


# status


def test_status_shows_latest_version_and_stale_build(project, no_docx_page_check):
    cv, _ = make_releasable(project)
    assert invoke("release", "acme").exit_code == 0

    result = invoke("status")
    assert result.exit_code == 0, result.output
    assert "acme" in result.output
    assert "v1" in result.output
    assert "up to date" in result.output

    cv.write_text(cv.read_text(encoding="utf-8") + "\nA later edit.\n", encoding="utf-8")
    result = invoke("status")
    assert result.exit_code == 0, result.output
    assert "stale" in result.output


def test_status_reports_drafts_that_were_never_built(project):
    create_application(project)
    result = invoke("status")
    assert result.exit_code == 0, result.output
    assert "none" in result.output
    assert "missing" in result.output


def test_status_without_drafts_is_not_an_error(project):
    result = invoke("status")
    assert result.exit_code == 0, result.output
    assert "No application drafts" in result.output


def test_status_survives_invalid_frontmatter(project):
    draft = project / "workspace" / "curriculum" / "acme" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text("---\ntitle: Jane Doe\nunknown_field: 1\n---\n\nBody.\n", encoding="utf-8")

    result = invoke("status")
    assert result.exit_code == 0, result.output
    assert "invalid draft" in result.output
    assert "unknown_field" in result.output


# Automatic project root


def write_cv(root: Path, body: str = VALID_CV_BODY) -> Path:
    draft = root / "workspace" / "curriculum" / "acme" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: Jane Doe\ndoc_type: curriculum\nlanguage: en\ntemplate: modern\n"
        "target_company: Acme Corp\ntarget_role: Solution Architect\n"
        "contact:\n  email: jane@example.com\n  phone: '+34 600 123 456'\n"
        "  linkedin: linkedin.com/in/jane\n---\n\n" + body,
        encoding="utf-8",
    )
    return draft


def test_build_from_subfolder_uses_root_templates_and_validates_from_root(project, monkeypatch):
    draft = write_cv(project)
    subfolder = draft.parent
    monkeypatch.chdir(subfolder)

    result = invoke("build", ".")
    assert result.exit_code == 0, result.output

    record = json.loads((subfolder / ".build.json").read_text(encoding="utf-8"))
    assert record["draft"]["pdf"]["template_path"] == "templates/curriculum/modern.html"

    monkeypatch.chdir(project)
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=project)
    assert report.is_valid is True, report.issues

    monkeypatch.chdir(subfolder)
    assert invoke("validate", ".").exit_code == 0


def test_publish_from_subfolder_uses_the_project_root(project, monkeypatch, no_docx_page_check):
    draft = write_cv(project)
    subfolder = draft.parent
    monkeypatch.chdir(subfolder)

    assert invoke("build", ".").exit_code == 0
    result = invoke("publish", ".")
    assert result.exit_code == 0, result.output
    assert (project / "published" / "curriculum" / "acme" / "v1").is_dir()
    assert not (subfolder / "published").exists()


def test_ingest_from_subfolder_uses_the_project_root(project, monkeypatch):
    raw = project / "resources" / "curriculum" / "raw"
    raw.mkdir(parents=True)
    (raw / "notes.txt").write_text("Normalized notes", encoding="utf-8")
    subfolder = project / "workspace" / "curriculum" / "acme"
    subfolder.mkdir(parents=True)
    monkeypatch.chdir(subfolder)

    result = invoke("ingest", "--domain", "curriculum")
    assert result.exit_code == 0, result.output
    assert (project / "resources" / "curriculum" / "normalized" / "notes.md").is_file()
    assert not (subfolder / "resources").exists()


def test_explicit_templates_option_takes_priority_from_a_subfolder(project, monkeypatch):
    shutil.copytree(project / "templates", project / "custom-templates")
    draft = write_cv(project)
    subfolder = draft.parent
    monkeypatch.chdir(subfolder)

    result = invoke("build", ".", "--templates", "../../../custom-templates")
    assert result.exit_code == 0, result.output
    record = json.loads((subfolder / ".build.json").read_text(encoding="utf-8"))
    assert record["draft"]["pdf"]["template_path"] == "custom-templates/curriculum/modern.html"


def test_ingest_explicit_dir_takes_priority(project, tmp_path):
    other = tmp_path / "other"
    raw = other / "resources" / "curriculum" / "raw"
    raw.mkdir(parents=True)
    (raw / "notes.txt").write_text("Explicit directory", encoding="utf-8")

    result = invoke("ingest", "--domain", "curriculum", "--dir", str(other))
    assert result.exit_code == 0, result.output
    assert (other / "resources" / "curriculum" / "normalized" / "notes.md").is_file()
    assert not (project / "resources" / "curriculum" / "normalized" / "notes.md").exists()


# Outside a project


@pytest.mark.parametrize(
    "args",
    [
        ["status"],
        ["new", "acme", "--company", "Acme Corp", "--role", "Solution Architect"],
        ["release", "acme"],
        ["ingest"],
    ],
)
def test_commands_outside_a_project_fail_cleanly(tmp_path, monkeypatch, args):
    monkeypatch.chdir(tmp_path)
    result = invoke(*args)
    assert result.exit_code == 1
    assert "project" in result.output.lower()
    assert "Traceback" not in result.output


def test_build_outside_a_project_explains_how_to_continue(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / "doc"
    directory.mkdir()
    (directory / "draft.md").write_text(
        "---\ntitle: Jane Doe\ndoc_type: curriculum\n---\n\nBody.\n", encoding="utf-8"
    )

    result = invoke("build", str(directory))
    assert result.exit_code == 1
    assert "project root" in result.output.lower() or "--templates" in result.output
    assert "Traceback" not in result.output


def test_publish_outside_a_project_fails_cleanly(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / "elsewhere" / "acme"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        "---\ntitle: Jane Doe\ndoc_type: curriculum\nlanguage: en\ntemplate: modern\n"
        "target_company: Acme Corp\ntarget_role: Solution Architect\n"
        "contact:\n  email: jane@example.com\n  phone: '+34 600 123 456'\n"
        "  linkedin: linkedin.com/in/jane\n---\n\n" + VALID_CV_BODY,
        encoding="utf-8",
    )
    assert invoke("build", str(directory), "--templates", str(TEMPLATES)).exit_code == 0

    result = invoke("publish", str(directory))
    assert result.exit_code == 1
    assert "project" in result.output.lower()
    assert "Traceback" not in result.output
    assert not (tmp_path / "published").exists()


@pytest.mark.parametrize("marker", [".git", "pyproject.toml"])
def test_unrelated_repository_is_not_a_project(tmp_path, monkeypatch, marker):
    (tmp_path / marker).mkdir()
    (tmp_path / "sub").mkdir()
    monkeypatch.chdir(tmp_path / "sub")
    result = runner.invoke(app, ["status"])
    assert result.exit_code == 1
    assert "Could not locate a DocForge project" in " ".join(result.output.split())
