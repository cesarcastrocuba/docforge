"""Tests for the reference-arch document type: fields, building blocks, and checks."""

from __future__ import annotations

import datetime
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
from docforge.packs.architecture.reference_arch import (
    OVERVIEW_TITLES,
    BuildingBlock,
    ReferenceArchFields,
    build_abbs_table,
    build_coverage_table,
    build_sbbs_table,
    building_blocks_from_rows,
    check_reference_arch,
    expand_reference_arch_tables,
    section_text,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]

SAMPLE_BLOCKS_CSV = (
    "id,name,kind,domain,realises,description,standard,lifecycle,owner\n"
    "ABB-01,API Gateway,abb,application,,Ingress routing capability,OpenAPI 3.1,current,Platform Team\n"
    "ABB-02,Event Broker,abb,application,,Event streaming capability,CloudEvents 1.0,current,Messaging Team\n"
    "SBB-01,Kong Gateway,sbb,application,ABB-01,Kong API Gateway deployment,RFC 7519,current,Platform Team\n"
    "SBB-02,Kafka Cluster,sbb,application,ABB-02,Managed Apache Kafka,Kafka Wire,current,Messaging Team\n"
)

OVERVIEW_DIAGRAM = (
    "```diagram\n"
    "type: c4-container\n"
    "id: fig-reference-arch-overview\n"
    "title: System Overview\n"
    "elements:\n"
    "  - {id: client, kind: container, label: Client, technology: Web, description: Consumer}\n"
    "  - {id: gw, kind: container, label: Gateway, technology: Kong, description: Ingress}\n"
    "relations:\n"
    "  - {from: client, to: gw, label: HTTPS}\n"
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
    overview: str = OVERVIEW_DIAGRAM,
    blocks: str | None = SAMPLE_BLOCKS_CSV,
    body: str | None = None,
    **extra_frontmatter,
) -> Path:
    case = root / "workspace" / "reference-arch" / "case"
    case.mkdir(parents=True, exist_ok=True)
    fm = {
        "title": "Integration Platform Reference Architecture",
        "doc_type": "reference-arch",
        "name": "Integration Platform",
        "domain": ["application", "technology"],
        "version": "1.0.0",
        "status": "approved",
        "owner": "Architecture Board",
        "review_date": "2026-11-23",
        "language": language,
        "date": "2026-11-23",
    }
    fm.update(extra_frontmatter)
    if blocks is not None:
        (case / "data").mkdir(exist_ok=True)
        (case / "data" / "building_blocks.csv").write_text(blocks, encoding="utf-8")
        fm["data"] = {"building_blocks": "data/building_blocks.csv"}

    header = "---\n" + yaml.safe_dump(fm) + "---\n\n"
    if body is None:
        content = (
            "# Purpose and Scope {#sec-purpose_and_scope}\n\nScope details.\n\n"
            "# Problem and Context {#sec-problem_and_context}\n\nProblem details.\n\n"
            "# Principles Applied {#sec-principles_applied}\n\nPrinciples details.\n\n"
            "# Architecture Overview {#sec-architecture_overview}\n\n"
            + overview
            + "\n# Architecture Building Blocks {#sec-architecture_building_blocks}\n\n"
            "<!-- reference-abbs -->\n\n"
            "# Solution Building Blocks {#sec-solution_building_blocks}\n\n"
            "<!-- reference-sbbs -->\n\n"
            "<!-- reference-coverage -->\n\n"
            "# Key Decisions {#sec-key_decisions}\n\nDecisions.\n\n"
            "# Quality Attributes {#sec-quality_attributes}\n\nAttributes.\n\n"
            "# Variations and Options {#sec-variations_and_options}\n\nOptions.\n\n"
            "# Constraints {#sec-constraints}\n\nConstraints.\n\n"
            "# Conformance {#sec-conformance}\n\nConformance.\n\n"
            "# Governance {#sec-governance}\n\nGovernance.\n"
        )
    else:
        content = body

    draft = case / "draft.md"
    draft.write_text(header + content, encoding="utf-8")
    return draft


def run_check(draft_path: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft_path, root=root, expand_data=False)
    report = ValidationReport(target_path=draft_path, is_valid=True)
    check_reference_arch(ir, root, report)
    return report


def codes(report: ValidationReport) -> set[str]:
    return {issue.rule for issue in report.issues}


# Discovery and Fields


def test_reference_arch_discovery():
    all_types = doc_types()
    assert "reference-arch" in all_types
    pack = pack_for("reference-arch")
    assert pack.name == "architecture"
    assert "reference-arch" in pack.doc_types
    assert pack_fields("reference-arch") is ReferenceArchFields

    merged = frontmatter_model("reference-arch")
    assert {"title", "doc_type", "name", "domain", "version", "status"}.issubset(
        set(merged.model_fields)
    )


def test_reference_arch_fields_validation():
    # Valid model with single string domain
    fm1 = ReferenceArchFields.model_validate(
        {
            "name": "Cloud Platform",
            "domain": "application",
            "version": "1.0.0",
            "status": "approved",
            "owner": "Arch Team",
            "review_date": "2026-11-23",
        }
    )
    assert fm1.name == "Cloud Platform"
    assert fm1.domain == "application"
    assert fm1.status == "approved"
    assert fm1.status_display == "Approved"
    assert fm1.domain_display == "Application"

    # Valid model with list of domains and date object
    fm2 = ReferenceArchFields.model_validate(
        {
            "name": "Data Reference",
            "domain": ["data", "technology"],
            "status": "draft",
            "review_date": datetime.date(2026, 11, 23),
        }
    )
    assert fm2.domain == ["data", "technology"]
    assert fm2.review_date == "2026-11-23"
    assert fm2.status_display == "Draft"
    assert "Data, Technology" in fm2.domain_display

    # Invalid domain
    with pytest.raises(ValidationError):
        ReferenceArchFields.model_validate(
            {"name": "X", "domain": "invalid-domain"}
        )

    # Invalid status
    with pytest.raises(ValidationError):
        ReferenceArchFields.model_validate(
            {"name": "X", "domain": "business", "status": "active"}
        )

    # Invalid review_date format
    with pytest.raises(ValidationError):
        ReferenceArchFields.model_validate(
            {"name": "X", "domain": "business", "review_date": "23/11/2026"}
        )

    # Unknown extra field forbidden
    with pytest.raises(ValidationError):
        ReferenceArchFields.model_validate(
            {"name": "X", "domain": "business", "extra": "invalid"}
        )


def test_reference_arch_cover_meta():
    fm_en = frontmatter_model("reference-arch").model_validate(
        {
            "title": "Ref Arch",
            "doc_type": "reference-arch",
            "name": "Integration Platform",
            "domain": ["application", "technology"],
            "version": "2.0.0",
            "status": "approved",
            "owner": "Principal Architect",
            "review_date": "2026-11-23",
            "language": "en",
        }
    )
    assert fm_en.cover_meta == {
        "Name": "Integration Platform",
        "Domain": "Application, Technology",
        "Version": "2.0.0",
        "Status": "Approved",
        "Owner": "Principal Architect",
        "Review date": "2026-11-23",
    }

    fm_es = frontmatter_model("reference-arch").model_validate(
        {
            "title": "Arq Ref",
            "doc_type": "reference-arch",
            "name": "Plataforma de Integración",
            "domain": ["application", "technology"],
            "version": "2.0.0",
            "status": "approved",
            "owner": "Arquitecto Principal",
            "review_date": "2026-11-23",
            "language": "es",
        }
    )
    assert fm_es.cover_meta == {
        "Nombre": "Plataforma de Integración",
        "Dominio": "Aplicación, Tecnología",
        "Versión": "2.0.0",
        "Estado": "Aprobado",
        "Responsable": "Arquitecto Principal",
        "Fecha de revisión": "2026-11-23",
    }


# Scaffold Validation


@pytest.mark.parametrize(
    "language,heading",
    [
        ("en", "Architecture Overview"),
        ("es", "Visión General de la Arquitectura"),
    ],
)
def test_reference_arch_scaffold_validates(
    tmp_path: Path, language: str, heading: str
):
    (tmp_path / "resources").mkdir(exist_ok=True)
    draft = create_document_scaffold(
        tmp_path,
        f"event-platform-{language}",
        doc_type="reference-arch",
        language=language,
    )[0]
    text = draft.read_text(encoding="utf-8")
    assert heading in text
    assert "type: c4-container" in text
    assert "<!-- reference-abbs -->" in text
    assert "<!-- reference-sbbs -->" in text
    assert "<!-- reference-coverage -->" in text

    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    check_reference_arch(ir, root=tmp_path, report=report)
    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors


# Preprocessors


def test_reference_arch_preprocessor_tables():
    raw_rows = [
        {
            "id": "ABB-01",
            "name": "API Gateway",
            "kind": "abb",
            "domain": "application",
            "realises": "",
            "description": "Ingress routing",
            "standard": "OpenAPI 3.1",
            "lifecycle": "current",
            "owner": "Platform Team",
        },
        {
            "id": "SBB-01",
            "name": "Kong Gateway",
            "kind": "sbb",
            "domain": "application",
            "realises": "ABB-01",
            "description": "Enterprise gateway",
            "standard": "RFC 7519",
            "lifecycle": "current",
            "owner": "Platform Team",
        },
    ]
    blocks = building_blocks_from_rows(raw_rows)

    # English tables
    abbs_en = build_abbs_table(blocks, "en")
    assert "| ID | Domain | Name | Description | Owner |" in abbs_en
    assert "| ABB-01 | Application | API Gateway | Ingress routing | Platform Team |" in abbs_en
    assert "{#tbl-reference-abbs}" in abbs_en

    sbbs_en = build_sbbs_table(blocks, "en")
    assert "| ID | Name | Realises | Standard | Lifecycle | Owner |" in sbbs_en
    assert "| SBB-01 | Kong Gateway | ABB-01 | RFC 7519 | Current | Platform Team |" in sbbs_en
    assert "{#tbl-reference-sbbs}" in sbbs_en

    cov_en = build_coverage_table(blocks, "en")
    assert "| ABB ID | ABB Name | Domain | Realising SBBs | Coverage |" in cov_en
    assert "| ABB-01 | API Gateway | Application | SBB-01 | Current |" in cov_en
    assert "{#tbl-reference-coverage}" in cov_en

    # Spanish tables
    abbs_es = build_abbs_table(blocks, "es")
    assert "| ID | Dominio | Nombre | Descripción | Responsable |" in abbs_es
    assert "| ABB-01 | Aplicación | API Gateway | Ingress routing | Platform Team |" in abbs_es

    sbbs_es = build_sbbs_table(blocks, "es")
    assert "| ID | Nombre | Realiza | Estándar | Ciclo de vida | Responsable |" in sbbs_es
    assert "| SBB-01 | Kong Gateway | ABB-01 | RFC 7519 | Actual | Platform Team |" in sbbs_es

    cov_es = build_coverage_table(blocks, "es")
    assert "| ID de ABB | Nombre de ABB | Dominio | SBB que lo realizan | Cobertura |" in cov_es
    assert "| ABB-01 | API Gateway | Aplicación | SBB-01 | Actual |" in cov_es


def test_reference_arch_expansion_without_data(tmp_path: Path):
    root = tmp_path / "nodata"
    draft = write_case(root, blocks=None)
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "<!-- reference-abbs -->" not in content
    assert "No architecture building blocks recorded" in content


# Checks


def test_reference_duplicate_id(tmp_path: Path):
    root = tmp_path / "dup"
    blocks = (
        "id,name,kind,domain,realises,description,standard,lifecycle,owner\n"
        "ABB-01,First Block,abb,application,,Desc,Std,current,Owner\n"
        "abb-01,Second Block,abb,application,,Desc,Std,current,Owner\n"
    )
    draft = write_case(root, blocks=blocks)
    report = run_check(draft, root)
    assert "reference_duplicate_id" in codes(report)
    assert not report.is_valid


def test_reference_unknown_abb(tmp_path: Path):
    root = tmp_path / "unknown_abb"
    blocks = (
        "id,name,kind,domain,realises,description,standard,lifecycle,owner\n"
        "ABB-01,Gateway,abb,application,,Desc,Std,current,Owner\n"
        "SBB-01,Kong,sbb,application,ABB-99,Desc,Std,current,Owner\n"
    )
    draft = write_case(root, blocks=blocks)
    report = run_check(draft, root)
    assert "reference_unknown_abb" in codes(report)
    assert not report.is_valid


def test_reference_overview_missing(tmp_path: Path):
    root = tmp_path / "missing_overview"
    draft = write_case(root, overview="Just some plain text without a diagram.\n")
    report = run_check(draft, root)
    assert "reference_overview_missing" in codes(report)
    assert not report.is_valid

    # Valid with c4-container
    root_ok = tmp_path / "ok_overview"
    draft_ok = write_case(root_ok, overview=OVERVIEW_DIAGRAM)
    report_ok = run_check(draft_ok, root_ok)
    assert "reference_overview_missing" not in codes(report_ok)


def test_reference_adr_unknown(tmp_path: Path):
    root = tmp_path / "adr_check"
    body = (
        "# Architecture Overview {#sec-architecture_overview}\n\n"
        + OVERVIEW_DIAGRAM
        + "\n# Key Decisions {#sec-key_decisions}\n\n"
        "We followed ADR-9999 for persistence.\n"
    )
    draft = write_case(root, body=body)
    report = run_check(draft, root)
    assert "adr_reference_unknown" in codes(report)
    assert not report.is_valid


def test_reference_abb_unrealised_warning(tmp_path: Path):
    root = tmp_path / "unrealised"
    blocks = (
        "id,name,kind,domain,realises,description,standard,lifecycle,owner\n"
        "ABB-01,Unrealised Block,abb,application,,Desc,Std,current,Owner\n"
    )
    draft = write_case(root, blocks=blocks)
    report = run_check(draft, root)
    assert "reference_abb_unrealised" in codes(report)
    assert report.is_valid  # warning only


def test_reference_retired_in_use_warning(tmp_path: Path):
    root = tmp_path / "retired_in_use"
    blocks = (
        "id,name,kind,domain,realises,description,standard,lifecycle,owner\n"
        "ABB-01,Legacy Storage,abb,data,,Desc,Std,current,Owner\n"
        "SBB-01,Old Database,sbb,data,ABB-01,Desc,Std,retired,Owner\n"
    )
    draft = write_case(root, blocks=blocks)
    report = run_check(draft, root)
    assert "reference_retired_in_use" in codes(report)
    assert report.is_valid  # warning only


def test_reference_data_error(tmp_path: Path):
    root = tmp_path / "data_err"
    # Row missing required 'id'
    blocks = (
        "id,name,kind,domain,realises,description,standard,lifecycle,owner\n"
        ",Missing ID,abb,application,,Desc,Std,current,Owner\n"
    )
    draft = write_case(root, blocks=blocks)
    report = run_check(draft, root)
    assert "reference_data" in codes(report)
    assert not report.is_valid

    # Missing lifecycle
    root2 = tmp_path / "data_lifecycle_missing"
    blocks2 = (
        "id,name,kind,domain,realises,description,standard,lifecycle,owner\n"
        "ABB-01,Block,abb,application,,Desc,Std,,Owner\n"
    )
    draft2 = write_case(root2, blocks=blocks2)
    report2 = run_check(draft2, root2)
    assert "reference_data" in codes(report2)
    assert not report2.is_valid


def test_reference_data_empty_warning(tmp_path: Path):
    root = tmp_path / "data_empty"
    # Header only
    blocks = "id,name,kind,domain,realises,description,standard,lifecycle,owner\n"
    draft = write_case(root, blocks=blocks)
    report = run_check(draft, root)
    assert "reference_data_empty" in codes(report)
    assert report.is_valid  # warning only

    # Non-empty file does not fire reference_data_empty
    root_ok = tmp_path / "data_not_empty"
    draft_ok = write_case(root_ok, blocks=SAMPLE_BLOCKS_CSV)
    report_ok = run_check(draft_ok, root_ok)
    assert "reference_data_empty" not in codes(report_ok)


def test_reference_sbb_without_realises_and_abb_with_realises(tmp_path: Path):
    root = tmp_path / "sbb_no_realises"
    blocks = (
        "id,name,kind,domain,realises,description,standard,lifecycle,owner\n"
        "ABB-01,ABB Realises,abb,application,SOMETHING,Desc,Std,current,Owner\n"
        "SBB-01,SBB Without Realises,sbb,application,,Desc,Std,current,Owner\n"
    )
    draft = write_case(root, blocks=blocks)
    report = run_check(draft, root)
    assert "reference_sbb_without_realises" in codes(report)
    assert "reference_abb_with_realises" in codes(report)
    assert report.is_valid  # both warnings

    # Normal case: neither warning fires
    root_ok = tmp_path / "realises_normal"
    draft_ok = write_case(root_ok, blocks=SAMPLE_BLOCKS_CSV)
    report_ok = run_check(draft_ok, root_ok)
    assert "reference_sbb_without_realises" not in codes(report_ok)
    assert "reference_abb_with_realises" not in codes(report_ok)


def test_reference_realises_case_and_list_and_delimiters(tmp_path: Path):
    root = tmp_path / "yaml_list_case"
    (root / "data").mkdir(parents=True, exist_ok=True)
    yaml_data = [
        {
            "id": "abb-app-01",
            "name": "API Gateway",
            "kind": "abb",
            "domain": "application",
            "description": "Gateway",
            "lifecycle": "current",
            "owner": "Team",
        },
        {
            "id": "abb-app-02",
            "name": "Event Stream",
            "kind": "abb",
            "domain": "application",
            "description": "Stream",
            "lifecycle": "current",
            "owner": "Team",
        },
        {
            "id": "sbb-kong",
            "name": "Kong",
            "kind": "sbb",
            "domain": "application",
            "realises": ["ABB-APP-01", "ABB-APP-02"],
            "description": "Kong Gateway",
            "lifecycle": "current",
            "owner": "Team",
        },
        {
            "id": "sbb-multi",
            "name": "Multi",
            "kind": "sbb",
            "domain": "application",
            "realises": "ABB-APP-01; abb-app-02",
            "description": "Multi Gateway",
            "lifecycle": "current",
            "owner": "Team",
        },
    ]
    with (root / "data" / "building_blocks.yaml").open("w", encoding="utf-8") as f:
        yaml.safe_dump(yaml_data, f)

    draft = write_case(root, blocks=None)
    # Update draft to point to yaml data file
    content = draft.read_text(encoding="utf-8")
    content = content.replace("data/building_blocks.csv", "data/building_blocks.yaml")
    draft.write_text(content, encoding="utf-8")

    report = run_check(draft, root)
    assert "reference_unknown_abb" not in codes(report)
    assert "reference_abb_unrealised" not in codes(report)
    assert report.is_valid


def test_section_text_heading_styles_and_fences(tmp_path: Path):
    root = tmp_path / "heading_tests"
    root.mkdir(parents=True, exist_ok=True)

    # 1. Plain heading matching
    body_plain = (
        "# Purpose and Scope\n\nIntro\n\n"
        "# Architecture Overview\n\n"
        + OVERVIEW_DIAGRAM
        + "\n# Architecture Building Blocks\n\nContent\n"
    )
    draft_plain = write_case(root / "plain", body=body_plain)
    ir_plain = parse_draft_markdown(draft_plain, root=root / "plain", expand_data=False)
    overview_plain = section_text(ir_plain.markdown_content, "architecture_overview", OVERVIEW_TITLES)
    assert overview_plain is not None
    assert OVERVIEW_DIAGRAM.strip() in overview_plain

    # 2. Closing hashes
    body_hashes = (
        "# Architecture Overview #\n\n"
        + OVERVIEW_DIAGRAM
        + "\n# Architecture Building Blocks ##\n\nContent\n"
    )
    draft_hashes = write_case(root / "hashes", body=body_hashes)
    ir_hashes = parse_draft_markdown(draft_hashes, root=root / "hashes", expand_data=False)
    overview_hashes = section_text(ir_hashes.markdown_content, "architecture_overview", OVERVIEW_TITLES)
    assert overview_hashes is not None
    assert OVERVIEW_DIAGRAM.strip() in overview_hashes

    # 3. Numbered headings
    body_num = (
        "# 4. Architecture Overview\n\n"
        + OVERVIEW_DIAGRAM
        + "\n# 5. Architecture Building Blocks\n\nContent\n"
    )
    draft_num = write_case(root / "numbered", body=body_num)
    ir_num = parse_draft_markdown(draft_num, root=root / "numbered", expand_data=False)
    overview_num = section_text(ir_num.markdown_content, "architecture_overview", OVERVIEW_TITLES)
    assert overview_num is not None
    assert OVERVIEW_DIAGRAM.strip() in overview_num

    # 4. Heading inside fence must NOT match
    body_fenced = (
        "# Purpose and Scope\n\n"
        "````markdown\n"
        "# Architecture Overview\n"
        "```diagram\n"
        "type: c4-container\n"
        "id: fig-inner\n"
        "```\n"
        "````\n\n"
        "# Next Section\n\nEnd\n"
    )
    draft_fenced = write_case(root / "fenced", body=body_fenced)
    ir_fenced = parse_draft_markdown(draft_fenced, root=root / "fenced", expand_data=False)
    # Overview section was only inside a fence, so section_text should be None
    assert section_text(ir_fenced.markdown_content, "architecture_overview", OVERVIEW_TITLES) is None

    # 5. Substring title must NOT match
    body_substr = (
        "# Architecture Overview Extended\n\n"
        + OVERVIEW_DIAGRAM
        + "\n# Next Section\n"
    )
    draft_substr = write_case(root / "substr", body=body_substr)
    ir_substr = parse_draft_markdown(draft_substr, root=root / "substr", expand_data=False)
    assert section_text(ir_substr.markdown_content, "architecture_overview", OVERVIEW_TITLES) is None


def test_reference_adr_errors_deterministic_sorting(tmp_path: Path):
    root = tmp_path / "adr_sort"
    body = (
        "# Architecture Overview {#sec-architecture_overview}\n\n"
        + OVERVIEW_DIAGRAM
        + "\n# Key Decisions {#sec-key_decisions}\n\n"
        "References ADR-0099 and ADR-0005 and ADR-0012.\n"
    )
    draft = write_case(root, body=body)
    report = run_check(draft, root)
    adr_issues = [issue for issue in report.issues if issue.rule == "adr_reference_unknown"]
    assert len(adr_issues) == 3
    # Check that error messages are sorted by ADR identifier
    assert "ADR-0005" in adr_issues[0].message
    assert "ADR-0012" in adr_issues[1].message
    assert "ADR-0099" in adr_issues[2].message


def test_reference_duplicate_id_case_variant_deduplication(tmp_path: Path):
    root = tmp_path / "dup_case"
    blocks = (
        "id,name,kind,domain,realises,description,standard,lifecycle,owner\n"
        "ABB-01,First Block,abb,application,,Desc,Std,current,Owner\n"
        "abb-01,Second Block,abb,application,,Desc,Std,current,Owner\n"
        "Abb-01,Third Block,abb,application,,Desc,Std,current,Owner\n"
    )
    draft = write_case(root, blocks=blocks)
    report = run_check(draft, root)
    dup_issues = [issue for issue in report.issues if issue.rule == "reference_duplicate_id"]
    # Should only emit ONE error for the canonical duplicate id
    assert len(dup_issues) == 1
    assert "abb-01" in dup_issues[0].message.lower()


# Example Verification


def test_reference_arch_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "reference-arch"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "building_blocks.csv").is_file()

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
            page.extract_text()
            for page in pypdf.PdfReader(str(example / "draft.pdf")).pages
        )
        assert "Cloud-Native Event Integration Platform" in text
        assert "API Gateway Capability" in text
        assert "Kong Enterprise" in text
        assert "ABB coverage by solution building blocks" in text
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                try:
                    path.unlink()
                except OSError:
                    pass
