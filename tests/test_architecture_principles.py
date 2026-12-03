"""Tests for the principles document type of the architecture pack."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from docforge import api
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import (
    clear_cache,
    doc_types,
    frontmatter_model,
    pack_checks,
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.principles import (
    PrinciplesFields,
    check_principles,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


PRINCIPLE = """## P-01 · Data is a shared asset

**Domain:** data

### Statement

Each attribute has one authoritative source.

### Rationale

Duplicate ownership produces conflicting records.

### Implications

New services read shared attributes through the data API.

### Status

Approved
"""


def _case(root: Path) -> Path:
    return root / "workspace" / "principles" / "case"


def _draft(root: Path, body: str, **frontmatter) -> Path:
    folder = _case(root)
    folder.mkdir(parents=True, exist_ok=True)
    data = {"title": "Principles", "doc_type": "principles", "language": "en", **frontmatter}
    path = folder / "draft.md"
    path.write_text(
        "---\n" + yaml.safe_dump(data, sort_keys=False) + "---\n\n" + body,
        encoding="utf-8",
    )
    return path


def _run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_principles(ir, root=root, report=report)
    return report


def _codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


# Discovery and fields


def test_principles_is_discovered_with_its_fields():
    assert pack_for("principles").name == "architecture"
    assert "principles" in doc_types()

    fields = pack_fields("principles")
    assert fields is not None
    assert fields.__name__ == "PrinciplesFields"

    model = frontmatter_model("principles")
    assert {"title", "scope", "owner", "data"} <= set(model.model_fields)
    assert "version" not in model.model_fields


def test_principles_fields_validate_the_declared_shape():
    model = PrinciplesFields.model_validate({"scope": "Customer platform", "owner": "Board"})
    assert model.scope == "Customer platform"
    assert model.owner == "Board"

    with pytest.raises(ValidationError):
        PrinciplesFields.model_validate({"scope": "x", "unknown": "y"})


# Scaffolds


@pytest.mark.parametrize(
    ("language", "purpose", "heading", "statement"),
    [
        ("en", "Purpose and Scope", "Every principle follows the TOGAF", "Statement"),
        ("es", "Propósito y Alcance", "Cada principio sigue la plantilla de TOGAF", "Declaración"),
    ],
)
def test_scaffold_validates_in_es_and_en(tmp_path, language, purpose, heading, statement):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "platform", doc_type="principles", language=language)[0]
    text = path.read_text(encoding="utf-8")
    assert purpose in text
    assert heading in text
    assert statement in text
    assert "P-01" in text

    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("principles", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)

    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors
    assert report.is_valid


# Checks


def test_a_complete_principle_passes(tmp_path):
    report = _run_check(_draft(tmp_path, "# Principles\n\n" + PRINCIPLE), tmp_path)
    assert "principle_incomplete" not in _codes(report)
    assert "principle_duplicate" not in _codes(report)
    assert "principle_domain_invalid" not in _codes(report)
    assert report.is_valid


def test_spanish_headings_are_recognised(tmp_path):
    body = (
        "# Principios\n\n"
        "## P-01 · Los datos son un activo\n\n"
        "**Dominio:** data\n\n"
        "### Declaración\n\nCada atributo tiene un origen.\n\n"
        "### Justificación\n\nDuplicar el origen genera conflictos.\n\n"
        "### Implicaciones\n\nLos servicios leen el atributo compartido.\n\n"
        "### Estado\n\nAprobado\n"
    )
    report = _run_check(_draft(tmp_path, body, language="es"), tmp_path)
    assert "principle_incomplete" not in _codes(report)
    assert report.is_valid


@pytest.mark.parametrize("missing", ["Statement", "Rationale", "Implications"])
def test_a_principle_missing_a_part_fires(tmp_path, missing):
    body = "# Principles\n\n" + PRINCIPLE
    start = body.index(f"### {missing}")
    end = body.index("###", start + 4) if "###" in body[start + 4 :] else len(body)
    report = _run_check(_draft(tmp_path, body[:start] + body[end:]), tmp_path)

    assert "principle_incomplete" in _codes(report)
    assert not report.is_valid


def test_an_empty_part_fires(tmp_path):
    body = "# Principles\n\n" + PRINCIPLE.replace(
        "Duplicate ownership produces conflicting records.", ""
    )
    report = _run_check(_draft(tmp_path, body), tmp_path)

    assert "principle_incomplete" in _codes(report)
    assert not report.is_valid


def test_a_comment_is_not_a_body(tmp_path):
    body = "# Principles\n\n" + PRINCIPLE.replace(
        "Duplicate ownership produces conflicting records.", "<!-- TODO -->"
    )
    report = _run_check(_draft(tmp_path, body), tmp_path)

    assert "principle_incomplete" in _codes(report)


def test_a_duplicate_id_fires(tmp_path):
    second = PRINCIPLE.replace(
        "Data is a shared asset", "Interfaces are contracts"
    )
    report = _run_check(_draft(tmp_path, "# Principles\n\n" + PRINCIPLE + "\n" + second), tmp_path)

    issues = [issue for issue in report.issues if issue.rule == "principle_duplicate"]
    assert len(issues) == 1
    assert "P-01" in issues[0].message
    assert not report.is_valid


def test_a_duplicate_name_fires(tmp_path):
    second = PRINCIPLE.replace("P-01", "P-02")
    report = _run_check(_draft(tmp_path, "# Principles\n\n" + PRINCIPLE + "\n" + second), tmp_path)

    issues = [issue for issue in report.issues if issue.rule == "principle_duplicate"]
    assert len(issues) == 1
    assert "data is a shared asset" in issues[0].message.casefold()
    assert not report.is_valid


def test_distinct_principles_do_not_fire(tmp_path):
    second = PRINCIPLE.replace("P-01", "P-02").replace(
        "Data is a shared asset", "Interfaces are contracts"
    )
    report = _run_check(_draft(tmp_path, "# Principles\n\n" + PRINCIPLE + "\n" + second), tmp_path)

    assert "principle_duplicate" not in _codes(report)


@pytest.mark.parametrize("domain", ["security", "negocio", "platform"])
def test_an_invalid_domain_warns(tmp_path, domain):
    body = "# Principles\n\n" + PRINCIPLE.replace("**Domain:** data", f"**Domain:** {domain}")
    report = _run_check(_draft(tmp_path, body), tmp_path)

    issues = [issue for issue in report.issues if issue.rule == "principle_domain_invalid"]
    assert len(issues) == 1
    assert issues[0].level == "warning"
    assert report.is_valid


@pytest.mark.parametrize("domain", ["business", "data", "application", "technology", "Data"])
def test_a_valid_domain_does_not_warn(tmp_path, domain):
    body = "# Principles\n\n" + PRINCIPLE.replace("**Domain:** data", f"**Domain:** {domain}")
    report = _run_check(_draft(tmp_path, body), tmp_path)
    assert "principle_domain_invalid" not in _codes(report)


def test_a_principle_without_a_domain_does_not_warn(tmp_path):
    body = "# Principles\n\n" + PRINCIPLE.replace("**Domain:** data\n\n", "")
    report = _run_check(_draft(tmp_path, body), tmp_path)
    assert "principle_domain_invalid" not in _codes(report)


# Generated principles


def _principles_file(root: Path) -> Path:
    path = _case(root) / "data" / "principles.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(
            [
                {
                    "id": "P-02",
                    "name": "Data is a shared asset",
                    "domain": "data",
                    "statement": "Each attribute has one authoritative source.",
                    "rationale": "Duplicates produce conflicting records.",
                    "implications": "New services read the data API.",
                    "status": "Approved",
                },
                {
                    "id": "P-01",
                    "name": "Build once for the programme",
                    "domain": "business",
                    "statement": "A capability needed twice is built once.",
                    "rationale": "Four copies cost four support burdens.",
                    "implications": "Teams fund the shared service.",
                    "status": "Proposed",
                },
            ],
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize(
    ("language", "labels", "domain_label"),
    [
        ("en", ["Statement", "Rationale", "Implications", "Status"], "Domain"),
        ("es", ["Declaración", "Justificación", "Implicaciones", "Estado"], "Dominio"),
    ],
)
def test_principles_are_generated_from_data(tmp_path, language, labels, domain_label):
    _principles_file(tmp_path)
    draft = _draft(
        tmp_path,
        language=language,
        data={"principles": "data/principles.yaml"},
        body="# Principles\n\nIntro.\n\n<!-- principles -->\n",
    )

    content = parse_draft_markdown(draft, root=tmp_path).markdown_content

    assert "<!-- principles -->" not in content
    assert content.index("## P-01 · Build once") < content.index("## P-02 · Data is a shared asset")
    for label in labels:
        assert f"### {label}" in content
    assert f"**{domain_label}:** Business" in content
    assert f"**{domain_label}:** Data" in content
    assert content.count("###") == 8


def test_principles_without_data_produce_a_note(tmp_path):
    draft = _draft(
        tmp_path,
        body="# Principles\n\nIntro.\n\n<!-- principles -->\n",
    )

    content = parse_draft_markdown(draft, root=tmp_path).markdown_content

    assert "<!-- principles -->" not in content
    assert "Write one H2 per principle" in content
    assert "### Statement" not in content


def test_generated_missing_parts_fire_the_incomplete_check(tmp_path):
    path = _case(tmp_path) / "data" / "principles.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(
            [{"id": "P-01", "name": "Half a principle", "domain": "data", "statement": "Only this."}],
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    draft = _draft(
        tmp_path,
        data={"principles": "data/principles.yaml"},
        body="# Principles\n\n<!-- principles -->\n",
    )
    report = _run_check(draft, tmp_path)

    assert "principle_incomplete" in _codes(report)
    assert not report.is_valid


# Example


def test_example_builds_and_validates():
    example_dir = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "principles"
    assert (example_dir / "draft.md").is_file()
    assert (example_dir / "data" / "principles.yaml").is_file()

    try:
        built = api.build(example_dir, formats=["docx", "pdf"])
        assert built.ok
        report = api.validate(example_dir, generate_previews=False)
        assert report.ok
        assert [problem for problem in report.problems if problem.severity == "error"] == []
    finally:
        for path in example_dir.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                try:
                    path.unlink()
                except OSError:
                    pass
        previews = example_dir / "previews"
        if previews.is_dir():
            for path in previews.iterdir():
                path.unlink()
            previews.rmdir()
