"""Tests for the data-architecture document type: fields, catalog and checks."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from docforge import api
from docforge.data import DataError
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import (
    clear_cache,
    doc_types,
    frontmatter_model,
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.data_architecture import (
    DataArchitectureFields,
    build_data_catalog,
    build_data_classification,
    build_data_ownership,
    check_data_architecture,
    entities_from_rows,
    expand_data_architecture_tables,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]
HEADER = [
    "entity",
    "domain",
    "owner",
    "steward",
    "classification",
    "system_of_record",
    "retention",
    "quality_dimensions",
]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def write_csv(path: Path, header: list[str], rows: list[list[str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def make_project(
    tmp_path: Path, entities=None, header=None, **frontmatter
) -> tuple[Path, Path]:
    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True)
    (root / "resources" / "contact.yaml").write_text(
        "name: Jane Doe\nemail: jane@example.com\nphone: '+34 600 000 000'\n",
        encoding="utf-8",
    )
    data = {}
    if entities is not None:
        write_csv(
            root / "workspace" / "data-architecture" / "case" / "data" / "entities.csv",
            header or HEADER,
            entities,
        )
        data["entities"] = "data/entities.csv"

    frontmatter = {
        "title": "Fictional Data Architecture",
        "doc_type": "data-architecture",
        "language": "en",
        "organisation": "Fictional Group",
        **frontmatter,
    }
    if data:
        frontmatter["data"] = data
    draft = root / "workspace" / "data-architecture" / "case" / "draft.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        "---\n" + yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True) + "---\n\n",
        encoding="utf-8",
    )
    return root, draft


def append_body(draft: Path, body: str) -> Path:
    draft.write_text(draft.read_text(encoding="utf-8") + body, encoding="utf-8")
    return draft


def run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_data_architecture(ir, root=root, report=report)
    return report


def codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


# Registry and fields


def test_data_architecture_is_discovered_as_an_architecture_type():
    assert pack_for("data-architecture").name == "architecture"
    assert "data-architecture" in doc_types()
    assert pack_fields("data-architecture") is DataArchitectureFields
    model = frontmatter_model("data-architecture")
    assert {
        "title",
        "organisation",
        "system",
        "version",
        "status",
        "owner",
        "data",
    } <= set(model.model_fields)


def test_data_architecture_fields_need_a_subject():
    with pytest.raises(ValidationError):
        DataArchitectureFields.model_validate({})
    with pytest.raises(ValidationError):
        DataArchitectureFields.model_validate({"version": "1.0"})
    assert DataArchitectureFields.model_validate({"organisation": "Group"}).organisation == "Group"
    assert DataArchitectureFields.model_validate({"system": "Platform"}).system == "Platform"
    with pytest.raises(ValidationError):
        DataArchitectureFields.model_validate({"organisation": "Group", "adr_id": 1})


def test_data_architecture_cover_fields_are_localised():
    assert DataArchitectureFields.COVER_FIELDS
    model = frontmatter_model("data-architecture")
    for attribute, label_es, label_en, _ in DataArchitectureFields.COVER_FIELDS:
        assert label_es and label_en
        assert attribute in model.model_fields, attribute

    english = model.model_validate(
        {
            "title": "Data architecture",
            "doc_type": "data-architecture",
            "organisation": "Fictional Group",
            "system": "Data platform",
            "version": "1.0",
            "language": "en",
        }
    )
    assert english.cover_meta == {
        "Organisation": "Fictional Group",
        "System": "Data platform",
        "Version": "1.0",
    }

    spanish = model.model_validate(
        {
            "title": "Arquitectura de datos",
            "doc_type": "data-architecture",
            "organisation": "Grupo Ficticio",
            "system": "Plataforma de datos",
            "language": "es",
        }
    )
    assert spanish.cover_meta == {
        "Organización": "Grupo Ficticio",
        "Sistema": "Plataforma de datos",
    }


# Scaffold


def test_data_architecture_scaffold_validates_in_english_and_spanish(tmp_path: Path):
    for language, title, flow in (
        ("en", "Data Domains and Ownership", "Data flow"),
        ("es", "Dominios de Datos y Propiedad", "Flujo de datos"),
    ):
        (tmp_path / "resources").mkdir(exist_ok=True)
        draft = create_document_scaffold(
            tmp_path, f"case-{language}", doc_type="data-architecture", language=language
        )[0]
        text = draft.read_text(encoding="utf-8")
        assert title in text
        assert flow in text
        assert "<!-- data-catalog -->" in text
        assert "type: dataflow" in text
        ir = parse_draft_markdown(draft, root=tmp_path)
        report = LongDocValidator().validate(ir, tmp_path)
        check_data_architecture(ir, root=tmp_path, report=report)
        errors = [issue for issue in report.issues if issue.level == "error"]
        assert errors == [], errors
        diagrams = api.diagram(draft, check=True)
        assert diagrams.problems == [], diagrams.problems


# Preprocessors


def test_data_catalog_is_generated_with_classification_labels(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        entities=[
            [
                "Customer",
                "Customer",
                "Customer Owner",
                "Customer Team",
                "confidential",
                "CRM",
                "7 years",
                "Accuracy; Completeness",
            ],
            [
                "Payment",
                "Finance",
                "Finance Owner",
                "Finance Team",
                "restricted",
                "Billing",
                "10 years",
                "",
            ],
        ],
    )
    append_body(draft, "# Conceptual Model {#sec-conceptual_model}\n\n<!-- data-catalog -->\n")

    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- data-catalog -->" not in content
    assert "| Entity | Domain | Owner | Steward |" in content
    assert "| Customer | Customer | Customer Owner | Customer Team |" in content
    assert "| Payment | Finance | Finance Owner | Finance Team |" in content
    assert (
        "| Entity | Classification | System of record | Retention | Quality dimensions |"
        in content
    )
    assert "| Customer | Confidential | CRM | 7 years | Accuracy, Completeness |" in content
    assert "| Payment | Restricted | Billing | 10 years | — |" in content
    assert ": Data entity catalog {#tbl-data-catalog}" in content
    assert ": Entity classification and lifecycle {#tbl-data-classification}" in content


def test_data_catalog_is_localised_in_spanish(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        entities=[
            [
                "Cliente",
                "Clientes",
                "Ana Torres",
                "Luis Gómez",
                "restricted",
                "CRM",
                "7 años",
                "Exactitud; Integridad",
            ],
        ],
        language="es",
    )
    append_body(draft, "# Modelo Conceptual {#sec-conceptual_model}\n\n<!-- data-catalog -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| Entidad | Dominio | Propietario | Custodio |" in content
    assert "| Cliente | Clientes | Ana Torres | Luis Gómez |" in content
    assert (
        "| Entidad | Clasificación | Sistema de registro | Retención | Dimensiones de calidad |"
        in content
    )
    assert "| Cliente | Restringido | CRM | 7 años | Exactitud, Integridad |" in content
    assert ": Catálogo de entidades de datos {#tbl-data-catalog}" in content
    assert (
        ": Clasificación y ciclo de vida de las entidades {#tbl-data-classification}"
        in content
    )


def test_data_ownership_groups_entities_by_domain(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        entities=[
            ["Customer", "Customer", "Ana", "Team A", "internal", "CRM", "7 years", ""],
            ["Address", "Customer", "Ana", "Team B", "internal", "CRM", "7 years", ""],
            ["Invoice", "Finance", "Luis", "Team C", "internal", "Billing", "7 years", ""],
        ],
    )
    append_body(
        draft,
        "# Data Domains {#sec-data_domains_and_ownership}\n\n<!-- data-ownership -->\n",
    )
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| Domain | Entities | Owners | Stewards |" in content
    assert "| Customer | 2 | Ana | Team A, Team B |" in content
    assert "| Finance | 1 | Luis | Team C |" in content
    assert "| **Total** | **3** |  |  |" in content
    assert ": Entities per domain {#tbl-data-ownership}" in content


def test_data_ownership_formats_spanish_counts():
    rows = [
        {"entity": f"entity-{index}", "domain": "Clientes", "owner": "Ana", "steward": "Luis"}
        for index in range(1000)
    ]
    table = build_data_ownership(entities_from_rows(rows), "es")
    assert "| Clientes | 1.000 | Ana | Luis |" in table
    assert "| **Total** | **1.000** |  |  |" in table
    assert ": Entidades por dominio {#tbl-data-ownership}" in table


def test_data_architecture_without_data_explains_the_marker(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(
        draft,
        "# Conceptual Model {#sec-conceptual_model}\n\n<!-- data-catalog -->\n"
        "<!-- data-ownership -->\n",
    )
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "<!-- data-catalog -->" not in content
    assert "No entities declared" in content
    assert "Data entity catalog" not in content

    root, draft = make_project(tmp_path / "es", language="es")
    append_body(draft, "# Modelo {#sec-conceptual_model}\n\n<!-- data-catalog -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "No se han declarado entidades" in content


def test_data_architecture_tables_are_deterministic():
    entities = entities_from_rows(
        [
            {"entity": "Invoice", "domain": "Finance", "owner": "Luis", "steward": "Team B"},
            {"entity": "Customer", "domain": "Customer", "owner": "Ana", "steward": "Team A"},
        ]
    )
    shuffled = list(reversed(entities))
    builders = (
        lambda items: build_data_catalog(items, "en"),
        lambda items: build_data_classification(items, "en"),
        lambda items: build_data_ownership(items, "en"),
    )
    for build in builders:
        first = build(entities)
        assert first == build(entities)
        assert first == build(shuffled)


def test_expand_data_architecture_tables_ignores_other_doc_types():
    assert (
        expand_data_architecture_tables(
            markdown="<!-- data-catalog -->",
            frontmatter=type("F", (), {"doc_type": "sad", "language": "en"})(),
            draft_path=Path("draft.md"),
        )
        == "<!-- data-catalog -->"
    )


# Checks


def test_data_entity_without_owner(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        entities=[["Customer", "Customer", "", "Team", "internal", "CRM", "7 years", ""]],
    )
    report = run_check(draft, root)
    assert "data_entity_without_owner" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        entities=[["Customer", "Customer", "Ana", "Team", "internal", "CRM", "7 years", ""]],
    )
    assert "data_entity_without_owner" not in codes(run_check(draft, root))


def test_data_unknown_classification(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        entities=[["Customer", "Customer", "Ana", "Team", "secret", "CRM", "7 years", ""]],
    )
    report = run_check(draft, root)
    assert "data_unknown_classification" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "empty",
        entities=[["Customer", "Customer", "Ana", "Team", "", "CRM", "7 years", ""]],
    )
    assert "data_unknown_classification" in codes(run_check(draft, root))

    root, draft = make_project(
        tmp_path / "ok",
        entities=[
            ["a", "D", "Ana", "Team", "public", "S", "", ""],
            ["b", "D", "Ana", "Team", "internal", "S", "", ""],
            ["c", "D", "Ana", "Team", "confidential", "S", "", ""],
            ["d", "D", "Ana", "Team", "restricted", "S", "7 years", ""],
        ],
    )
    assert "data_unknown_classification" not in codes(run_check(draft, root))


def test_data_restricted_without_retention_is_a_warning(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        entities=[["Payment", "Finance", "Ana", "Team", "restricted", "Billing", "", ""]],
    )
    report = run_check(draft, root)
    assert "data_restricted_without_retention" in codes(report)
    assert report.is_valid

    root, draft = make_project(
        tmp_path / "with-retention",
        entities=[["Payment", "Finance", "Ana", "Team", "restricted", "Billing", "10 years", ""]],
    )
    assert "data_restricted_without_retention" not in codes(run_check(draft, root))

    root, draft = make_project(
        tmp_path / "internal",
        entities=[["Note", "Finance", "Ana", "Team", "internal", "Billing", "", ""]],
    )
    assert "data_restricted_without_retention" not in codes(run_check(draft, root))


def test_data_catalog_unreadable(tmp_path: Path):
    root, draft = make_project(tmp_path)
    data_file = root / "workspace" / "data-architecture" / "case" / "data" / "entities.yaml"
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text("not: a list\n", encoding="utf-8")
    text = draft.read_text(encoding="utf-8").replace(
        "title: Fictional Data Architecture",
        "title: Fictional Data Architecture\ndata:\n  entities: data/entities.yaml",
    )
    draft.write_text(text, encoding="utf-8")

    report = run_check(draft, root)
    assert "data_catalog_unreadable" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        entities=[["Customer", "Customer", "Ana", "Team", "internal", "CRM", "7 years", ""]],
    )
    assert "data_catalog_unreadable" not in codes(run_check(draft, root))


def test_entities_from_rows_skips_only_blank_rows():
    entities = entities_from_rows(
        [
            {
                "entity": "",
                "domain": "",
                "owner": "",
                "steward": "",
                "classification": "",
                "system_of_record": "",
                "retention": "",
                "quality_dimensions": "",
            },
            {"entity": "Customer", "domain": "Customer", "owner": "Ana"},
        ]
    )
    assert [item.entity for item in entities] == ["Customer"]


def test_entities_from_rows_rejects_a_row_without_an_entity():
    with pytest.raises(DataError, match="row 1 has no 'entity'"):
        entities_from_rows([{"entity": "", "domain": "", "owner": "Ana"}])
    with pytest.raises(DataError, match="row 2 has no 'entity'"):
        entities_from_rows(
            [
                {"entity": "Customer", "domain": "Customer"},
                {"entity": "", "owner": "Ana"},
            ]
        )


def test_data_architecture_data_without_an_entity_column_is_unreadable(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        entities=[
            [
                "Customer",
                "Customer",
                "Ana",
                "Team",
                "internal",
                "CRM",
                "7 years",
                "",
            ],
        ],
        header=[
            "name",
            "domain",
            "owner",
            "steward",
            "classification",
            "system_of_record",
            "retention",
            "quality_dimensions",
        ],
    )
    report = run_check(draft, root)
    assert "data_catalog_unreadable" in codes(report)
    assert not report.is_valid


def test_data_architecture_data_with_a_row_without_entity_is_unreadable(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        entities=[
            ["Customer", "Customer", "Ana", "Team", "internal", "CRM", "7 years", ""],
            ["", "Finance", "Luis", "Team", "internal", "Billing", "7 years", ""],
        ],
    )
    report = run_check(draft, root)
    assert "data_catalog_unreadable" in codes(report)
    assert not report.is_valid


# Example


def test_data_architecture_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "data-architecture"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "entities.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        assert (example / "draft.docx").is_file()
        assert (example / "draft.pdf").is_file()

        report = api.validate(example, generate_previews=False)
        assert report.problems == [], report.problems

        diagrams = api.diagram(example / "draft.md", check=True)
        assert diagrams.problems == [], diagrams.problems
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                path.unlink()
