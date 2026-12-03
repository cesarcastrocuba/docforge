"""Tests for the lld document type: fields, traceability and IEEE 1016 checks."""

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
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.lld import (
    LldFields,
    check_lld,
    expand_lld_traceability,
    section_text,
    traceability_table,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]

REQUIREMENTS = (
    "id,requirement,design_element,test\n"
    "R-01,The order receives a unique identifier,Order Ledger,IT-ORDER-ID\n"
    "R-02,An unavailable line is rejected,Domain Rules,UT-AVAILABILITY\n"
    "R-03,An accepted order is never lost,Outbox Publisher,IT-OUTBOX-REPLAY\n"
)

COMPOSITION_DIAGRAM = (
    "```diagram\n"
    "type: c4-component\n"
    "id: fig-lld-composition\n"
    "title: Order intake composition\n"
    "elements:\n"
    "  - {id: adapter, kind: component, label: Adapter, technology: ASP.NET Core,"
    " description: Validates each request}\n"
    "  - {id: domain, kind: component, label: Domain, technology: C#,"
    " description: Applies the rules}\n"
    "relations:\n"
    "  - {from: adapter, to: domain, label: Passes the validated command}\n"
    "```\n"
)

INTERACTION_DIAGRAM = (
    "```diagram\n"
    "type: sequence\n"
    "id: fig-lld-interaction\n"
    "title: Key scenario\n"
    "participants:\n"
    "  - {id: client, kind: system, label: Client, external: true}\n"
    "  - {id: adapter, kind: container, label: Adapter}\n"
    "messages:\n"
    "  - {from: client, to: adapter, label: Sends a command}\n"
    "```\n"
)


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def write_case(
    root: Path,
    *,
    language: str = "en",
    composition: str = COMPOSITION_DIAGRAM,
    interaction: str = INTERACTION_DIAGRAM,
    requirements: str | None = REQUIREMENTS,
    body: str | None = None,
    **frontmatter,
) -> Path:
    case = root / "workspace" / "lld" / "case"
    case.mkdir(parents=True, exist_ok=True)
    data = {
        "title": "Detailed design",
        "doc_type": "lld",
        "system": "Fictional Retail Platform",
        "component": "Order Intake Service",
        "version": "1.0.0",
        "status": "draft",
        "owner": "Order Platform Team",
        "language": language,
    }
    if requirements is not None:
        (case / "data").mkdir(exist_ok=True)
        (case / "data" / "requirements.csv").write_text(requirements, encoding="utf-8")
        data["requirements"] = "data/requirements.csv"
    data.update(frontmatter)
    draft = case / "draft.md"
    default_body = (
        "# Introduction {#sec-introduction}\n\nA detailed design.\n\n"
        f"# Composition {{#sec-composition}}\n\n@fig-lld-composition shows the modules.\n\n{composition}\n"
        f"# Interaction {{#sec-interaction}}\n\n@fig-lld-interaction shows the scenario.\n\n{interaction}\n"
        "# Traceability {#sec-traceability}\n\n<!-- lld-traceability -->\n"
    )
    draft.write_text(
        "---\n"
        + yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
        + "---\n\n"
        + (body if body is not None else default_body),
        encoding="utf-8",
    )
    return draft


def run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_lld(ir, root=root, report=report)
    return report


def codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


# Registry and fields


def test_lld_is_discovered_as_an_architecture_type():
    assert pack_for("lld").name == "architecture"
    assert "lld" in doc_types()
    assert pack_fields("lld") is LldFields
    model = frontmatter_model("lld")
    assert {
        "title",
        "system",
        "component",
        "version",
        "status",
        "owner",
        "sad",
        "requirements",
        "data",
    } <= set(model.model_fields)


def test_lld_fields_accept_the_ieee_1016_front_matter():
    fields = LldFields.model_validate(
        {
            "system": "Retail",
            "component": "Order Intake",
            "version": "1.0",
            "status": "REVIEW",
            "owner": "Platform",
            "sad": "../sad/draft.md",
            "requirements": "data/requirements.csv",
        }
    )
    assert fields.status == "review"
    assert fields.sad == "../sad/draft.md"
    assert LldFields.model_validate({}).status is None

    with pytest.raises(ValidationError):
        LldFields.model_validate({"status": "approved-ish"})
    with pytest.raises(ValidationError):
        LldFields.model_validate({"unknown_field": "x"})
    for status in ("draft", "review", "approved", "superseded"):
        assert LldFields.model_validate({"status": status}).status == status


def test_lld_cover_fields_are_localized():
    model = frontmatter_model("lld")
    english = model.model_validate(
        {
            "title": "Design",
            "doc_type": "lld",
            "system": "Retail",
            "component": "Order Intake",
            "version": "1.0",
            "status": "approved",
            "owner": "Platform",
            "sad": "../sad/draft.md",
            "language": "en",
        }
    )
    assert english.cover_meta == {
        "System": "Retail",
        "Component": "Order Intake",
        "Version": "1.0",
        "Status": "Approved",
        "Owner": "Platform",
        "Referenced SAD": "../sad/draft.md",
    }

    spanish = model.model_validate(
        {
            "title": "Diseño",
            "doc_type": "lld",
            "system": "Comercio",
            "component": "Recepción de Pedidos",
            "version": "1.0",
            "status": "review",
            "language": "es",
        }
    )
    assert spanish.cover_meta["Sistema"] == "Comercio"
    assert spanish.cover_meta["Componente"] == "Recepción de Pedidos"
    assert spanish.cover_meta["Estado"] == "En revisión"
    assert "Owner" not in spanish.cover_meta


# Scaffold


@pytest.mark.parametrize(
    ("language", "heading"),
    [("en", "Design Stakeholders and Concerns"), ("es", "Interesados del Diseño y sus Preocupaciones")],
)
def test_lld_scaffold_validates_in_english_and_spanish(
    tmp_path: Path, language: str, heading: str
):
    (tmp_path / "resources").mkdir(exist_ok=True)
    draft = create_document_scaffold(
        tmp_path, f"order-intake-{language}", doc_type="lld", language=language
    )[0]
    text = draft.read_text(encoding="utf-8")
    assert heading in text
    assert "type: c4-component" in text
    assert "type: sequence" in text
    assert "<!-- lld-traceability -->" in text

    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    check_lld(ir, root=tmp_path, report=report)
    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors
    assert "No requirements declared" in ir.markdown_content or "No se han declarado" in ir.markdown_content


# Traceability preprocessor


def test_traceability_table_lists_the_requirements_in_file_order(tmp_path: Path):
    root = tmp_path / "project"
    draft = write_case(root)
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- lld-traceability -->" not in content
    assert "| ID | Requirement | Design element | Test |" in content
    assert "| R-01 | The order receives a unique identifier | Order Ledger | IT-ORDER-ID |" in content
    assert "| R-03 | An accepted order is never lost | Outbox Publisher | IT-OUTBOX-REPLAY |" in content
    assert content.index("R-01") < content.index("R-02") < content.index("R-03")
    assert ": Requirements traceability matrix {#tbl-lld-traceability}" in content


def test_traceability_table_accepts_spaced_column_names_and_sorts_nothing(tmp_path: Path):
    rows = [
        {"id": "R-2", "requirement": "Second", "Design element": "B", "Test": "T-2"},
        {"id": "R-1", "requirement": "First", "design_element": "A", "test": "T-1"},
    ]
    table = traceability_table(rows, "en")
    assert "| R-2 | Second | B | T-2 |" in table
    assert table.index("R-2") < table.index("R-1")
    assert table == traceability_table(rows, "en")


def test_traceability_table_is_localized(tmp_path: Path):
    root = tmp_path / "project"
    draft = write_case(root, language="es")
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "| ID | Requisito | Elemento de diseño | Prueba |" in content
    assert ": Matriz de trazabilidad {#tbl-lld-traceability}" in content


def test_traceability_without_data_explains_the_marker(tmp_path: Path):
    root = tmp_path / "project"
    draft = write_case(root, requirements=None)
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "<!-- lld-traceability -->" not in content
    assert "No requirements declared" in content
    assert "Requirements traceability matrix" not in content


def test_expand_lld_traceability_ignores_other_doc_types():
    marker = "<!-- lld-traceability -->"
    assert (
        expand_lld_traceability(
            markdown=marker,
            frontmatter=type("F", (), {"doc_type": "sad", "language": "en"})(),
            draft_path=Path("draft.md"),
        )
        == marker
    )


# Checks


def test_lld_composition_missing(tmp_path: Path):
    report = run_check(
        write_case(tmp_path / "missing", composition="The modules are described in prose.\n"),
        tmp_path / "missing",
    )
    assert "lld_composition_missing" in codes(report)
    assert not report.is_valid

    root = tmp_path / "ok"
    assert "lld_composition_missing" not in codes(run_check(write_case(root), root))


def test_lld_interaction_missing_is_a_warning(tmp_path: Path):
    root = tmp_path / "missing"
    report = run_check(write_case(root, interaction="Steps one and two.\n"), root)
    warning = [issue for issue in report.issues if issue.rule == "lld_interaction_missing"]
    assert warning and warning[0].level == "warning"
    assert report.is_valid

    root = tmp_path / "ok"
    assert "lld_interaction_missing" not in codes(run_check(write_case(root), root))


def test_heading_like_lines_inside_fences_do_not_end_a_section(tmp_path: Path):
    composition = COMPOSITION_DIAGRAM.replace("elements:", "# white box\nelements:")
    interaction = INTERACTION_DIAGRAM.replace("participants:", "# actors\nparticipants:")
    root = tmp_path / "project"
    report = run_check(write_case(root, composition=composition, interaction=interaction), root)
    assert "lld_composition_missing" not in codes(report)
    assert "lld_interaction_missing" not in codes(report)

    body = (
        "# Composition {#sec-composition}\n\n"
        "```diagram\n"
        "type: c4-component\n"
        "# white box\nelements: []\n"
        "```\n\n"
        "# Interaction {#sec-interaction}\n\n"
        "Prose only.\n"
    )
    text = section_text(body, "composition", ("Composition",))
    assert text is not None
    assert "# white box" in text
    assert "Interaction" not in text
    assert section_text(body, "interaction", ("Interaction",)) == "\nProse only."


def test_lld_requirement_untraced(tmp_path: Path):
    rows = (
        "id,requirement,design_element,test\n"
        "R-01,Traced requirement,Order Ledger,IT-01\n"
        "R-02,No design element,,IT-02\n"
        "R-03,No test,Order Ledger,\n"
    )
    root = tmp_path / "untraced"
    report = run_check(write_case(root, requirements=rows), root)
    warnings = [issue for issue in report.issues if issue.rule == "lld_requirement_untraced"]
    assert len(warnings) == 2
    assert all(issue.level == "warning" for issue in warnings)
    messages = " ".join(issue.message for issue in warnings)
    assert "R-02" in messages and "design element" in messages
    assert "R-03" in messages and "test" in messages
    assert report.is_valid

    root = tmp_path / "ok"
    assert "lld_requirement_untraced" not in codes(run_check(write_case(root), root))


def test_lld_adr_references_must_exist(tmp_path: Path):
    root = tmp_path / "unknown"
    write_case(root, body="# Composition {#sec-composition}\n\n" + COMPOSITION_DIAGRAM + "\nADR-0042 records the decision.\n")
    report = run_check(root / "workspace" / "lld" / "case" / "draft.md", root)
    assert "adr_reference_unknown" in codes(report)
    assert not report.is_valid

    known = tmp_path / "known"
    adr = known / "workspace" / "adr" / "0042-event-driven"
    adr.mkdir(parents=True)
    (adr / "draft.md").write_text(
        "---\ntitle: Event driven\ndoc_type: adr\nadr_id: 42\nstatus: accepted\ndate: '2026-11-01'\n---\n\n# Context\n\nText.\n",
        encoding="utf-8",
    )
    write_case(
        known,
        body="# Composition {#sec-composition}\n\n"
        + COMPOSITION_DIAGRAM
        + "\n# Interaction {#sec-interaction}\n\n"
        + INTERACTION_DIAGRAM
        + "\nADR-0042 records the decision.\n",
    )
    assert "adr_reference_unknown" not in codes(
        run_check(known / "workspace" / "lld" / "case" / "draft.md", known)
    )


def test_lld_data_reports_an_unreadable_file(tmp_path: Path):
    root = tmp_path / "project"
    draft = write_case(root)
    text = draft.read_text(encoding="utf-8").replace(
        "requirements: data/requirements.csv", "requirements: data/missing.csv"
    )
    draft.write_text(text, encoding="utf-8")
    report = run_check(draft, root)
    assert "lld_data" in codes(report)
    assert not report.is_valid


# Example


def test_lld_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "lld"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "requirements.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        assert (example / "draft.docx").is_file()
        assert (example / "draft.pdf").is_file()

        report = api.validate(example, generate_previews=False)
        assert report.ok, report.problems
        assert [p for p in report.problems if p.severity == "error"] == []
        assert [p for p in report.problems if p.severity == "warning"] == []

        diagrams = api.diagram(example / "draft.md", check=True)
        assert diagrams.ok, diagrams.problems
        assert [p for p in diagrams.problems if p.severity == "warning"] == []

        import pypdf

        text = "".join(
            page.extract_text() for page in pypdf.PdfReader(str(example / "draft.pdf")).pages
        )
        assert "Requirements traceability matrix" in text
        assert "IT-OUTBOX-REPLAY" in text
        assert "Order Intake Service, internal composition" in text
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                try:
                    path.unlink()
                except OSError:
                    pass
