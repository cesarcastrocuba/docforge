"""Tests for the DOCX deliverable and the build, validate and publish controls."""

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pypdf
import pytest
from docx import Document
from docx.oxml.ns import qn
from typer.testing import CliRunner

from docforge import doctor as doctor_module
from docforge.cli import app
from docforge.publish.manager import DuplicateReleaseError, ReleaseManager
from docforge.renderers.base import DraftError, final_output_stem, parse_draft_markdown
from docforge.renderers.docx_renderer import DocxRenderer
from docforge.renderers.pdf_renderer import PdfRenderer
from docforge.validate.checker import DocumentValidator

from support import builtin_templates

runner = CliRunner()
TEMPLATES = builtin_templates()
BODY = (
    "## Experience\n\n### Acme Corp | Solution Architect\n\n"
    "January 2020 – Present\n\n"
    "Solution architect with a long record of integration work across Europe.\n"
)


def frontmatter(**overrides) -> str:
    fields = {
        "title": "Ana María Núñez",
        "doc_type": "curriculum",
        "language": "en",
        "template": "modern",
        "target_company": "Acme Corp",
        "target_role": "Architect",
        "contact": "{email: ana@example.com, phone: '+34 600 123 456', linkedin: linkedin.com/in/ana}",
    }
    fields.update(overrides)
    lines = "".join(f"{key}: {value}\n" for key, value in fields.items() if value is not None)
    return f"---\n{lines}---\n\n"


def write_draft(directory: Path, body: str = BODY, **overrides) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    draft = directory / "draft.md"
    draft.write_text(frontmatter(**overrides) + body, encoding="utf-8")
    return draft


def render_docx(tmp_path: Path, body: str, **overrides):
    draft = write_draft(tmp_path / "doc", body, **overrides)
    output = tmp_path / "doc" / "draft.docx"
    result = DocxRenderer().render(parse_draft_markdown(draft), output, TEMPLATES)
    assert result.success, result.error_message
    return Document(str(output)), output


def body_paragraphs(doc):
    return [p for p in doc.paragraphs if p.text]


def find(doc, text: str):
    return next(p for p in doc.paragraphs if text in p.text)


def build(directory: Path, *extra):
    return runner.invoke(app, ["build", str(directory), "--templates", str(TEMPLATES), *extra])


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    """A project root with an empty workspace, used as the working directory."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def no_docx_page_check(monkeypatch):
    """Skip the slow LibreOffice conversion in tests about something else."""
    monkeypatch.setattr(DocumentValidator, "_count_docx_pages", lambda self, path, soffice: 1)


# Single parser: Markdown features the old line-based DOCX parser got wrong


def test_docx_numbered_lists_are_real_and_restart(tmp_path):
    doc, _ = render_docx(tmp_path, "1. first\n2. second\n\nBreak.\n\n1. other\n")
    first, second, other = find(doc, "first"), find(doc, "second"), find(doc, "other")
    assert first.style.name == "List Number"
    assert first.text == "first"

    def num_id(paragraph):
        return paragraph._p.pPr.numPr.numId.val

    assert num_id(first) == num_id(second)
    assert num_id(first) != num_id(other)


def test_docx_nested_list_uses_second_level_style(tmp_path):
    doc, _ = render_docx(tmp_path, "- parent\n    - child\n")
    assert find(doc, "parent").style.name == "List Bullet"
    assert find(doc, "child").style.name == "List Bullet 2"
    assert find(doc, "parent").text == "parent"


def test_docx_links_are_real_hyperlinks(tmp_path):
    doc, output = render_docx(tmp_path, "See [my site](https://example.com/x) now.\n")
    paragraph = find(doc, "See")
    links = paragraph._p.findall(qn("w:hyperlink"))
    assert len(links) == 1
    target = doc.part.rels[links[0].get(qn("r:id"))].target_ref
    assert target == "https://example.com/x"
    assert "[my site]" not in paragraph.text
    assert "my site" in "".join(t.text for t in links[0].iter(qn("w:t")))


def test_docx_literal_asterisks_survive(tmp_path):
    doc, _ = render_docx(tmp_path, "Capacity is 5 * 3 * 2 units.\n")
    assert "5 * 3 * 2" in find(doc, "Capacity").text


def test_docx_inline_code_and_emphasis(tmp_path):
    doc, _ = render_docx(tmp_path, "Run `make all` with **care** and *speed*.\n")
    paragraph = find(doc, "Run")
    assert "`" not in paragraph.text and "*" not in paragraph.text
    runs = {run.text: run for run in paragraph.runs}
    assert runs["make all"].font.name == "Courier New"
    assert runs["care"].font.bold is True
    assert runs["speed"].font.italic is True


def test_docx_heading_levels_use_word_styles(tmp_path):
    doc, _ = render_docx(tmp_path, "## Experience\n\n### Acme | Role\n\n#### Detail\n\nText here.\n")
    assert find(doc, "EXPERIENCE").style.name == "Heading 1"
    assert find(doc, "Acme | Role").style.name == "Heading 2"
    detail = find(doc, "Detail")
    assert detail.style.name == "Heading 3"
    assert "#" not in detail.text


def test_docx_heading_styles_keep_the_document_look(tmp_path):
    doc, _ = render_docx(tmp_path, BODY)
    heading_1 = doc.styles["Heading 1"]
    assert heading_1.font.name == "Calibri"
    fonts = heading_1.element.rPr.find(qn("w:rFonts"))
    assert fonts.get(qn("w:asciiTheme")) is None
    assert heading_1.element.rPr.find(qn("w:color")).get(qn("w:themeColor")) is None


def test_docx_table_blockquote_and_comment(tmp_path):
    body = "| A | B |\n|---|---|\n| one | two |\n\n> quoted text\n\n<!-- hidden -->\n\nAfter.\n"
    doc, _ = render_docx(tmp_path, body)
    assert doc.tables[0].cell(1, 1).text == "two"
    assert doc.tables[0].cell(0, 0).paragraphs[0].runs[0].font.bold is True
    assert find(doc, "quoted").paragraph_format.left_indent > 0
    assert not any("hidden" in p.text for p in doc.paragraphs)


def test_docx_matches_pdf_typography(tmp_path):
    doc, _ = render_docx(tmp_path, "It's the team's work -- done.\n")
    assert "It’s the team’s" in find(doc, "team").text


# Metadata and page setup


def test_docx_metadata_and_page(tmp_path):
    doc, _ = render_docx(tmp_path, BODY, language="es")
    core = doc.core_properties
    assert core.author == "Ana María Núñez"
    assert core.last_modified_by == "Ana María Núñez"
    assert core.title == "Ana María Núñez - Currículum Vitae - Acme Corp"
    assert core.comments == ""
    assert core.language == "es-ES"
    assert core.created.year >= 2026

    section = doc.sections[0]
    assert round(section.page_width.mm) == 210 and round(section.page_height.mm) == 297

    lang = doc.styles.element.xpath("w:docDefaults/w:rPrDefault/w:rPr/w:lang")[0]
    assert lang.get(qn("w:val")) == "es-ES"


def test_docx_is_byte_identical_across_time(tmp_path):
    draft = write_draft(tmp_path / "doc")
    ir = parse_draft_markdown(draft)
    first = tmp_path / "first.docx"
    second = tmp_path / "second.docx"
    DocxRenderer().render(ir, first, TEMPLATES)
    time.sleep(2.1)  # ZIP timestamps have a resolution of two seconds
    DocxRenderer().render(ir, second, TEMPLATES)
    assert first.read_bytes() == second.read_bytes()


def test_cover_letter_keeps_recipient_and_signature(tmp_path):
    doc, _ = render_docx(tmp_path, "Dear team,\n\nA letter body long enough to matter.\n", doc_type="cover_letter")
    texts = [p.text for p in body_paragraphs(doc)]
    assert texts[2] == "Acme Corp\nRe: Architect"
    assert texts[-1] == "Sincerely,\n\nAna María Núñez"


# Author


def test_docx_author_can_be_set_explicitly(tmp_path):
    doc, _ = render_docx(tmp_path, BODY, author='"Otra Persona"')
    assert doc.core_properties.author == "Otra Persona"
    assert doc.core_properties.last_modified_by == "Otra Persona"


def test_generic_document_author_defaults_to_contact_name(tmp_path):
    body = BODY
    draft = tmp_path / "doc" / "draft.md"
    draft.parent.mkdir()
    draft.write_text("---\ntitle: Informe anual\ndoc_type: generic\ncontact:\n  name: Eva Ruiz\n---\n\n" + body, encoding="utf-8")
    output = tmp_path / "doc" / "draft.docx"
    assert DocxRenderer().render(parse_draft_markdown(draft), output, TEMPLATES).success
    assert Document(str(output)).core_properties.author == "Eva Ruiz"


@pytest.mark.parametrize(
    "overrides, expected",
    [
        ({}, "Ana María Núñez"),
        ({"author": '"Otra Persona"'}, "Otra Persona"),
        ({"doc_type": "cover_letter"}, "Ana María Núñez"),
        ({"template": "executive", "author": '"Otra Persona"'}, "Otra Persona"),
    ],
)
def test_pdf_declares_author(tmp_path, overrides, expected):
    ir = parse_draft_markdown(write_draft(tmp_path / "doc", **overrides))
    output = tmp_path / "out.pdf"
    result = PdfRenderer().render(ir, output, TEMPLATES)
    assert result.success, result.error_message
    assert pypdf.PdfReader(str(output)).metadata.author == expected


# Final names


def test_final_name_is_ascii_and_derived_from_frontmatter(tmp_path):
    fm = parse_draft_markdown(write_draft(tmp_path, target_company='"Northwind, Contract IT"')).frontmatter
    assert final_output_stem(fm) == "Ana_Maria_Nunez_CV_Northwind"


def test_final_name_for_spanish_cover_letter(tmp_path):
    fm = parse_draft_markdown(write_draft(tmp_path, doc_type="cover_letter", language="es")).frontmatter
    assert final_output_stem(fm) == "Ana_Maria_Nunez_Carta_Presentacion_Acme_Corp"


def test_output_name_overrides_and_cannot_escape_the_release(tmp_path):
    fm = parse_draft_markdown(write_draft(tmp_path, output_name='"../Mi CV final"')).frontmatter
    assert final_output_stem(fm) == "Mi_CV_final"


def test_publish_uses_final_names_and_keeps_draft_names_in_workspace(project, no_docx_page_check):
    directory = project / "workspace" / "curriculum" / "acme"
    write_draft(directory)
    assert build(directory).exit_code == 0

    result = runner.invoke(app, ["publish", str(directory)])
    assert result.exit_code == 0, result.output

    release = project / "published" / "curriculum" / "acme" / "v1"
    assert (release / "Ana_Maria_Nunez_CV_Acme_Corp.pdf").exists()
    assert (release / "Ana_Maria_Nunez_CV_Acme_Corp.docx").exists()
    assert not (release / "draft.pdf").exists()
    assert (directory / "draft.pdf").exists()
    meta = json.loads((release / "release.json").read_text(encoding="utf-8"))
    assert "Ana_Maria_Nunez_CV_Acme_Corp.pdf" in meta["files"]


# Build control


def test_validate_fails_when_nothing_was_built(tmp_path):
    report = DocumentValidator().validate_package(write_draft(tmp_path))
    assert report.is_valid is False
    assert sum(issue.rule == "missing_artifact" for issue in report.issues) == 2


def test_validate_passes_after_build(project, no_docx_page_check):
    write_draft(project / "doc")
    assert build(project / "doc").exit_code == 0
    report = DocumentValidator().validate_package(project / "doc" / "draft.md")
    assert report.is_valid is True, report.issues


def test_validate_fails_when_draft_changes_after_build(project, no_docx_page_check):
    draft = write_draft(project / "doc")
    assert build(project / "doc").exit_code == 0
    draft.write_text(draft.read_text(encoding="utf-8") + "\nA later edit.\n", encoding="utf-8")

    report = DocumentValidator().validate_package(draft)
    assert report.is_valid is False
    assert sum(issue.rule == "stale_artifact" for issue in report.issues) == 2


def test_build_and_validate_share_the_cwd_root_for_an_outside_draft(
    tmp_path, monkeypatch, no_docx_page_check
):
    project = tmp_path / "project"
    (project / "workspace").mkdir(parents=True)
    outside = tmp_path / "outside"
    write_draft(outside)
    monkeypatch.chdir(project)

    built = runner.invoke(app, ["build", str(outside), "--templates", str(TEMPLATES)])
    assert built.exit_code == 0, built.output

    result = runner.invoke(app, ["validate", str(outside)])
    assert result.exit_code == 0, result.output
    assert "disappeared" not in result.output


def test_validate_fails_when_template_changes_after_build(project, no_docx_page_check):
    templates = project / "tpl"
    shutil.copytree(TEMPLATES, templates)
    draft = write_draft(project / "doc")
    assert runner.invoke(app, ["build", str(project / "doc"), "--templates", str(templates)]).exit_code == 0

    template = templates / "curriculum" / "modern.html"
    template.write_text(template.read_text(encoding="utf-8") + "\n<!-- changed -->\n", encoding="utf-8")

    issues = DocumentValidator().validate_package(draft).issues
    stale = [issue.message for issue in issues if issue.rule == "stale_artifact"]
    assert len(stale) == 1 and "draft.pdf" in stale[0]


def test_partial_build_does_not_hide_a_stale_format(project, no_docx_page_check):
    draft = write_draft(project / "doc")
    assert build(project / "doc").exit_code == 0
    draft.write_text(draft.read_text(encoding="utf-8") + "\nA later edit.\n", encoding="utf-8")
    assert build(project / "doc", "--formats", "pdf").exit_code == 0

    issues = DocumentValidator().validate_package(draft).issues
    stale = [issue.message for issue in issues if issue.rule == "stale_artifact"]
    assert len(stale) == 1 and "draft.docx" in stale[0]


def test_publish_refuses_stale_artifacts_and_says_why(project, no_docx_page_check):
    directory = project / "workspace" / "curriculum" / "acme"
    draft = write_draft(directory)
    assert build(directory).exit_code == 0
    draft.write_text(draft.read_text(encoding="utf-8") + "\nLater.\n", encoding="utf-8")

    result = runner.invoke(app, ["publish", str(directory)])
    assert result.exit_code == 1
    assert "stale_artifact" in result.output
    assert not (project / "published").exists()


def test_build_record_has_no_timestamps(project):
    write_draft(project / "doc")
    assert build(project / "doc").exit_code == 0
    first = (project / "doc" / ".build.json").read_bytes()
    assert build(project / "doc").exit_code == 0
    assert (project / "doc" / ".build.json").read_bytes() == first


# Duplicate versions


def test_publish_rejects_identical_version_unless_forced(project, no_docx_page_check):
    directory = project / "workspace" / "curriculum" / "acme"
    write_draft(directory)
    assert build(directory).exit_code == 0
    assert runner.invoke(app, ["publish", str(directory)]).exit_code == 0

    second = runner.invoke(app, ["publish", str(directory)])
    assert second.exit_code == 1
    assert "identical to v1" in second.output
    published = project / "published" / "curriculum" / "acme"
    assert not (published / "v2").exists()

    forced = runner.invoke(app, ["publish", str(directory), "--force"])
    assert forced.exit_code == 0, forced.output
    assert (published / "v2").exists()


def test_rebuilding_after_touching_the_draft_is_still_a_duplicate(project, no_docx_page_check):
    directory = project / "workspace" / "curriculum" / "acme"
    draft = write_draft(directory)
    assert build(directory).exit_code == 0
    ReleaseManager(base_dir=project).publish_release(draft)

    time.sleep(0.01)
    draft.touch()
    assert build(directory).exit_code == 0
    with pytest.raises(DuplicateReleaseError):
        ReleaseManager(base_dir=project).publish_release(draft)


def test_template_change_allows_a_new_version(project, no_docx_page_check):
    templates = project / "tpl"
    shutil.copytree(TEMPLATES, templates)
    directory = project / "workspace" / "curriculum" / "acme"
    draft = write_draft(directory)
    build_args = ["build", str(directory), "--templates", str(templates)]
    assert runner.invoke(app, build_args).exit_code == 0
    ReleaseManager(base_dir=project).publish_release(draft)

    template = templates / "curriculum" / "modern.html"
    template.write_text(template.read_text(encoding="utf-8") + "\n<!-- changed -->\n", encoding="utf-8")
    assert runner.invoke(app, build_args).exit_code == 0

    assert ReleaseManager(base_dir=project).publish_release(draft).name == "v2"


# Automatic domain


def test_publish_takes_domain_from_doc_type(project, no_docx_page_check):
    directory = project / "workspace" / "cover_letter" / "acme"
    write_draft(directory, doc_type="cover_letter")
    assert build(directory).exit_code == 0
    assert runner.invoke(app, ["publish", str(directory)]).exit_code == 0
    assert (project / "published" / "cover_letter" / "acme" / "v1").is_dir()
    assert not (project / "published" / "curriculum").exists()


def test_publish_domain_option_overrides_doc_type(project, no_docx_page_check):
    directory = project / "workspace" / "curriculum" / "acme"
    write_draft(directory)
    assert build(directory).exit_code == 0
    assert runner.invoke(app, ["publish", str(directory), "-d", "archive"]).exit_code == 0
    assert (project / "published" / "archive" / "acme" / "v1").is_dir()


# DOCX page limit


def test_docx_page_limit_warns_without_soffice(project, monkeypatch):
    draft = write_draft(project / "doc", max_pages=1)
    assert build(project / "doc").exit_code == 0

    real_which = shutil.which
    monkeypatch.setattr(shutil, "which", lambda name: None if name == "soffice" else real_which(name))
    report = DocumentValidator().validate_package(draft, generate_previews=False)
    assert report.is_valid is True
    assert any(issue.level == "warning" and issue.rule == "docx_pages_unchecked" for issue in report.issues)


def _prepare_overflow(project, monkeypatch, has_calibri: bool) -> Path:
    draft = write_draft(project / "doc", max_pages=1)
    assert build(project / "doc").exit_code == 0
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(DocumentValidator, "_count_docx_pages", lambda self, path, soffice: 3)
    monkeypatch.setattr(DocumentValidator, "_has_calibri_metrics", lambda self: has_calibri)
    return draft


def test_docx_page_limit_is_an_error_with_matching_font(project, monkeypatch):
    draft = _prepare_overflow(project, monkeypatch, has_calibri=True)
    report = DocumentValidator().validate_package(draft, generate_previews=False)
    assert report.is_valid is False
    assert any(issue.rule == "max_pages_exceeded" and "DOCX" in issue.message for issue in report.issues)
    assert report.page_counts["docx"] == 3


def test_docx_page_limit_is_a_warning_with_substituted_font(project, monkeypatch):
    draft = _prepare_overflow(project, monkeypatch, has_calibri=False)
    report = DocumentValidator().validate_package(draft, generate_previews=False)
    assert report.is_valid is True
    assert any(issue.rule == "docx_pages_approximate" for issue in report.issues)


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is not installed")
def test_docx_page_count_with_real_libreoffice(project):
    long_body = "".join(f"## Section {i}\n\nParagraph number {i} with some text.\n\n" for i in range(90))
    draft = write_draft(project / "doc", long_body, max_pages=9)
    assert build(project / "doc").exit_code == 0
    report = DocumentValidator().validate_package(draft, generate_previews=False)
    assert report.page_counts["docx"] >= 2


# Strict frontmatter


def test_frontmatter_typo_is_reported_with_a_suggestion(tmp_path):
    with pytest.raises(DraftError, match=r"unknown field 'max_page' \(did you mean 'max_pages'\?\)"):
        parse_draft_markdown(write_draft(tmp_path, max_page=1))


def test_build_reports_frontmatter_typo_without_traceback(project):
    write_draft(project / "doc", max_page=1)
    result = build(project / "doc")
    assert result.exit_code == 1
    assert "max_pages" in result.output
    assert "Traceback" not in result.output
    assert isinstance(result.exception, SystemExit)


def test_build_reports_missing_template_without_falling_back(project):
    write_draft(project / "doc", template="nonexistent")
    result = build(project / "doc")
    assert result.exit_code == 1
    assert "nonexistent" in result.output and "executive" in result.output
    assert not (project / "doc" / "draft.pdf").exists()


def test_build_reports_unknown_format(project):
    write_draft(project / "doc")
    result = build(project / "doc", "--formats", "rtf")
    assert result.exit_code == 1
    assert "rtf" in result.output
    assert isinstance(result.exception, SystemExit)


def test_validate_reports_frontmatter_typo(tmp_path):
    report = DocumentValidator().validate_package(write_draft(tmp_path, max_page=1))
    assert report.is_valid is False
    assert "max_pages" in report.issues[0].message


# Previews


@pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="pdftoppm is not installed")
def test_validate_removes_previews_of_pages_that_no_longer_exist(project, no_docx_page_check):
    draft = write_draft(project / "doc")
    assert build(project / "doc").exit_code == 0
    previews = project / "doc" / "previews"
    previews.mkdir()
    old = previews / "draft_page-7.png"
    old.write_bytes(b"old")

    report = DocumentValidator().validate_package(draft)
    assert not old.exists()
    assert report.preview_images
    assert all(path.exists() for path in report.preview_images)


def test_build_discards_previews_of_the_previous_build(project):
    write_draft(project / "doc")
    previews = project / "doc" / "previews"
    previews.mkdir()
    old = previews / "draft_page-1.png"
    old.write_bytes(b"old")
    assert build(project / "doc").exit_code == 0
    assert not old.exists()


def test_publish_does_not_generate_previews(project, no_docx_page_check):
    directory = project / "workspace" / "curriculum" / "acme"
    write_draft(directory)
    assert build(directory).exit_code == 0
    assert runner.invoke(app, ["publish", str(directory)]).exit_code == 0
    assert not (directory / "previews").exists()


def test_publish_does_not_copy_existing_previews(project, no_docx_page_check):
    directory = project / "workspace" / "curriculum" / "acme"
    write_draft(directory)
    assert build(directory).exit_code == 0

    previews = directory / "previews"
    previews.mkdir()
    (previews / "draft_page-1.png").write_bytes(b"preview")

    assert runner.invoke(app, ["publish", str(directory)]).exit_code == 0

    release = project / "published" / "curriculum" / "acme" / "v1"
    assert not (release / "previews").exists()
    meta = json.loads((release / "release.json").read_text(encoding="utf-8"))
    assert not any(name.endswith(".png") for name in meta["files"])


# Doctor and imports


def test_cli_import_does_not_load_weasyprint():
    code = "import sys, docforge.cli; sys.exit('weasyprint' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], check=False, env={"PYTHONPATH": "src"}).returncode == 0


def test_doctor_reports_weasyprint_load_failure(monkeypatch):
    real_import = doctor_module.importlib.import_module

    def fake_import(name):
        if name == "weasyprint":
            raise OSError("cannot load library 'libpango-1.0-0'\nmore detail")
        return real_import(name)

    monkeypatch.setattr(doctor_module.importlib, "import_module", fake_import)
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0, result.output
    assert "Some requirements are missing" in result.output
    assert doctor_module.check_environment()["python_packages"]["weasyprint"]["error"].startswith("cannot load")


def test_doctor_treats_missing_tools_as_optional(monkeypatch):
    real_which = shutil.which
    monkeypatch.setattr(shutil, "which", lambda name: None if name == "soffice" else real_which(name))
    assert doctor_module.check_environment()["status"] == "warning"


def test_doctor_drops_unrelated_tools():
    assert not {"docker", "herdr"} & set(doctor_module.check_environment()["system_binaries"])


def test_doctor_requires_the_template_font(monkeypatch):
    monkeypatch.setattr(doctor_module, "_font_installed", lambda family: False)
    assert doctor_module.check_environment()["status"] == "error"


def test_pdf_render_reports_weasyprint_load_failure(tmp_path, monkeypatch):
    real_import = __import__

    def fake_import(name, *args, **kwargs):
        if name == "weasyprint":
            raise OSError("cannot load library 'libpango-1.0-0'")
        return real_import(name, *args, **kwargs)

    ir = parse_draft_markdown(write_draft(tmp_path))
    monkeypatch.setattr("builtins.__import__", fake_import)
    result = PdfRenderer().render(ir, tmp_path / "out.pdf", TEMPLATES)
    assert result.success is False
    assert "libpango" in result.error_message


# Regression against the versions already delivered


def _comparable(text: str) -> str:
    """Ignore what the shared parser changes on purpose: typographic quotes and line layout."""
    table = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})
    return re.sub(r"\s+", " ", text.translate(table)).strip()


FIXTURES = Path(__file__).parent / "fixtures" / "applications"


@pytest.mark.parametrize("domain", ["curriculum", "cover_letter"])
def test_realistic_draft_produces_the_recorded_docx_text(tmp_path, domain):
    """A fictitious application stands in for the delivered ones, so the suite needs no real data."""
    copy = tmp_path / "draft.md"
    shutil.copy2(FIXTURES / domain / "draft.md", copy)
    output = tmp_path / "draft.docx"
    assert DocxRenderer().render(parse_draft_markdown(copy), output, TEMPLATES).success

    text = _comparable("\n".join(p.text for p in Document(str(output)).paragraphs))
    assert text == (FIXTURES / domain / "expected-docx.txt").read_text(encoding="utf-8").strip()
