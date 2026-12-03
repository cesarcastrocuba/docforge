"""Tests for the arch-review document type (SEI ATAM)."""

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
from docforge.packs.architecture.arch_review import (
    ArchReviewFields,
    check_arch_review,
    findings_table,
    summary_table,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


FINDINGS = (
    "id,title,severity,quality_attribute,status,owner,due,recommendation\n"
    "AR-01,Settlement retries duplicate entries,critical,Reliability,open,Ana Ruiz,2026-12-15,Add an idempotency key\n"
    "AR-02,No alert for queue backlog,high,Performance efficiency,accepted,Luis Mora,2026-12-05,Alert on queue depth\n"
    "AR-03,Audit retention is short,medium,Security,mitigated,Eva Sol,2027-01-31,Retain audit records for 400 days\n"
)


def write_case(
    root: Path,
    rows: str = FINDINGS,
    language: str = "en",
    body: str | None = None,
    with_data: bool = True,
) -> Path:
    case = root / "workspace" / "arch-review" / "case"
    case.mkdir(parents=True, exist_ok=True)
    frontmatter = {
        "title": "Review",
        "doc_type": "arch-review",
        "system": "Ledger",
        "review_date": "2026-11-18",
        "method": "atam",
        "language": language,
    }
    if with_data:
        (case / "data").mkdir(exist_ok=True)
        (case / "data" / "findings.csv").write_text(rows, encoding="utf-8")
        frontmatter["data"] = {"findings": "data/findings.csv"}
    draft = case / "draft.md"
    draft.write_text(
        "---\n"
        + yaml.safe_dump(frontmatter, sort_keys=False)
        + "---\n\n"
        + (body or "# Findings {#sec-findings}\n\n<!-- review-findings -->\n\n<!-- review-summary -->\n"),
        encoding="utf-8",
    )
    return draft


def run_check(root: Path, rows: str, language: str = "en") -> ValidationReport:
    draft = write_case(root, rows=rows, language=language)
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_arch_review(ir, root=root, report=report)
    return report


def test_pack_discovery_and_fields():
    assert pack_for("arch-review").name == "architecture"
    assert "arch-review" in doc_types()
    assert pack_fields("arch-review") is ArchReviewFields

    merged = frontmatter_model("arch-review")
    assert {"system", "review_date", "reviewers", "scope", "method", "data"} <= set(
        merged.model_fields
    )
    instance = merged.model_validate(
        {
            "title": "Review",
            "doc_type": "arch-review",
            "system": "Ledger",
            "review_date": "2026-11-18",
            "method": "ATAM",
            "reviewers": "Ana Ruiz",
            "language": "en",
        }
    )
    assert instance.system == "Ledger"
    assert instance.method == "atam"
    assert instance.method_display == "ATAM"
    assert instance.cover_meta == {
        "System": "Ledger",
        "Method": "ATAM",
        "Reviewers": "Ana Ruiz",
        "Review date": "2026-11-18",
    }
    assert instance.reviewers == ["Ana Ruiz"]

    spanish = merged.model_validate(
        {"title": "Revisión", "doc_type": "arch-review", "method": "well-architected", "language": "es"}
    )
    assert spanish.method_display == "Well-Architected"
    assert spanish.cover_meta == {"Método": "Well-Architected"}

    with pytest.raises(ValidationError):
        ArchReviewFields.model_validate({"method": "formal"})
    with pytest.raises(ValidationError):
        ArchReviewFields.model_validate({"unknown_field": "x"})


@pytest.mark.parametrize(
    ("language", "heading"),
    [("en", "Executive Summary"), ("es", "Resumen Ejecutivo")],
)
def test_scaffold_validates_in_es_and_en(tmp_path: Path, language: str, heading: str):
    draft = create_document_scaffold(
        tmp_path, "ledger-review", doc_type="arch-review", language=language
    )[0]
    text = draft.read_text(encoding="utf-8")
    assert heading in text
    assert "<!-- review-findings -->" in text

    ir = parse_draft_markdown(draft, root=tmp_path)
    assert "<!-- review-findings -->" not in ir.markdown_content
    report = LongDocValidator().validate(ir, root=tmp_path)
    check_arch_review(ir, root=tmp_path, report=report)

    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors
    assert "No findings recorded" in ir.markdown_content or "No hay hallazgos" in ir.markdown_content


def test_generated_tables_sort_by_severity_and_format_numbers():
    rows = [
        {"id": "AR-03", "severity": "medium", "status": "mitigated", "recommendation": "C"},
        {"id": "AR-01", "severity": "critical", "status": "open", "recommendation": "A"},
        {"id": "AR-02", "severity": "high", "status": "accepted", "recommendation": "B"},
    ]
    english = findings_table(rows, "en")
    assert english.index("AR-01") < english.index("AR-02") < english.index("AR-03")
    assert "Critical" in english and "Mitigated" in english

    english_summary = summary_table(rows, "en")
    assert "33.3%" in english_summary
    assert "100.0%" in english_summary

    spanish = findings_table(rows, "es")
    assert "Crítica" in spanish
    spanish_summary = summary_table(rows, "es")
    assert "33,3%" in spanish_summary
    assert "100,0%" in spanish_summary


def test_preprocessor_expands_both_markers_in_english_and_spanish(tmp_path: Path):
    for language, share, header in (
        ("en", "33.3%", "| Severity |"),
        ("es", "33,3%", "| Gravedad |"),
    ):
        draft = write_case(tmp_path / language, language=language)
        markdown = parse_draft_markdown(draft, root=tmp_path / language).markdown_content
        assert "<!-- review-findings -->" not in markdown
        assert "<!-- review-summary -->" not in markdown
        assert "| ID |" in markdown
        assert header in markdown
        assert share in markdown
        assert "{#tbl-review-findings}" in markdown
        assert "{#tbl-review-summary}" in markdown


def test_without_data_the_markers_become_a_note(tmp_path: Path):
    draft = write_case(tmp_path, with_data=False)
    markdown = parse_draft_markdown(draft, root=tmp_path).markdown_content
    assert "_No findings recorded._" in markdown
    assert "| ID |" not in markdown


def test_review_finding_incomplete_fires_and_passes(tmp_path: Path):
    bad = (
        "id,title,severity,quality_attribute,status,owner,due,recommendation\n"
        "AR-01,No severity,,Reliability,open,Ana Ruiz,2026-12-15,Fix it\n"
        "AR-02,No recommendation,high,Security,open,Luis Mora,2026-12-15,\n"
    )
    report = run_check(tmp_path / "bad", bad)
    assert not report.is_valid
    assert [i.rule for i in report.issues].count("review_finding_incomplete") == 2

    report_ok = run_check(tmp_path / "ok", FINDINGS)
    assert "review_finding_incomplete" not in [i.rule for i in report_ok.issues]


def test_review_severity_invalid_fires_for_severity_and_status(tmp_path: Path):
    bad = (
        "id,title,severity,quality_attribute,status,owner,due,recommendation\n"
        "AR-01,Odd severity,urgent,Reliability,open,Ana Ruiz,2026-12-15,Fix it\n"
        "AR-02,Odd status,high,Reliability,waiting,Ana Ruiz,2026-12-15,Fix it\n"
    )
    report = run_check(tmp_path, bad)
    assert not report.is_valid
    issues = [i for i in report.issues if i.rule == "review_severity_invalid"]
    assert len(issues) == 2
    assert any("urgent" in issue.message for issue in issues)
    assert any("waiting" in issue.message for issue in issues)


def test_review_finding_unowned_only_warns_for_critical_and_high(tmp_path: Path):
    rows = (
        "id,title,severity,quality_attribute,status,owner,due,recommendation\n"
        "AR-01,No owner,critical,Reliability,open,,,Fix it\n"
        "AR-02,No due,high,Reliability,open,Ana Ruiz,,Fix it\n"
        "AR-03,Low without owner,low,Usability,open,,,Fix it\n"
        "AR-04,Owned high,high,Reliability,open,Ana Ruiz,2026-12-15,Fix it\n"
    )
    report = run_check(tmp_path, rows)
    warnings = [i for i in report.issues if i.rule == "review_finding_unowned"]
    assert len(warnings) == 2
    assert all(issue.level == "warning" for issue in warnings)
    assert all("AR-03" not in issue.message for issue in warnings)
    assert all("AR-04" not in issue.message for issue in warnings)


def test_example_builds():
    example = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "arch-review"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "findings.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        report = api.validate(example, generate_previews=False)
        assert report.ok, report.problems
        assert [p for p in report.problems if p.severity == "error"] == []

        import pypdf
        from docx import Document

        text = "".join(
            page.extract_text() for page in pypdf.PdfReader(str(example / "draft.pdf")).pages
        )
        assert "Architecture review findings" in text
        assert "Findings by severity and status" in text
        assert "Method: ATAM" in text
        assert "atam" not in text

        docx_text = "\n".join(p.text for p in Document(str(example / "draft.docx")).paragraphs)
        assert "Method: ATAM" in docx_text
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (path.suffix in (".pdf", ".docx") or path.name == ".build.json"):
                try:
                    path.unlink()
                except OSError:
                    pass


TREE = (
    "id,attribute,refinement,scenario,importance,difficulty\n"
    "UT-02,Reliability,Settlement,A retried batch posts once,H,M\n"
    "UT-01,Reliability,Settlement,A lost callback is replayed,high,high\n"
    "UT-03,Security,Least privilege,Reports cannot read raw tables,M,L\n"
)


def _with_tree(draft: Path, tree: str = TREE) -> Path:
    (draft.parent / "data" / "utility-tree.csv").write_text(tree, encoding="utf-8")
    text = draft.read_text(encoding="utf-8").replace(
        "  findings: data/findings.csv\n",
        "  findings: data/findings.csv\n  utility_tree: data/utility-tree.csv\n",
    )
    draft.write_text(text, encoding="utf-8")
    return draft


def _check(root: Path, draft: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_arch_review(ir, root=root, report=report)
    return report


def test_the_utility_tree_reads_as_a_tree_ranked_high_first(tmp_path: Path):
    from docforge.packs.architecture.arch_review import expand_arch_review_tables

    draft = _with_tree(write_case(tmp_path, body="# Tree\n\n<!-- utility-tree -->\n"))
    ir = parse_draft_markdown(draft, root=tmp_path)
    text = expand_arch_review_tables(
        markdown="<!-- utility-tree -->", frontmatter=ir.frontmatter, draft_path=draft, root=tmp_path
    )
    rows = [line for line in text.splitlines() if line.startswith("| ") and "UT-" in line]
    assert [row.split(" | ")[2] for row in rows] == ["UT-01", "UT-02", "UT-03"]
    assert rows[0].startswith("| **Reliability** | Settlement | UT-01")
    assert rows[1].startswith("|  |  | UT-02")
    assert "| H | H |" in rows[0]
    assert "{#tbl-review-utility-tree}" in text
    assert _check(tmp_path, draft).issues == []


def test_an_atam_review_without_a_utility_tree_is_warned(tmp_path: Path):
    report = _check(tmp_path, write_case(tmp_path))
    assert [issue.rule for issue in report.issues] == ["review_utility_tree_missing"]
    assert report.is_valid


def test_utility_tree_rows_need_their_fields_and_a_ranking(tmp_path: Path):
    bad = (
        "id,attribute,refinement,scenario,importance,difficulty\n"
        "UT-01,Reliability,,A retried batch posts once,H,X\n"
        "UT-01,Security,Least privilege,Reports cannot read raw tables,M,L\n"
    )
    report = _check(tmp_path, _with_tree(write_case(tmp_path), bad))
    rules = [issue.rule for issue in report.issues]
    assert rules.count("review_utility_incomplete") == 2  # no refinement; id used twice
    assert rules.count("review_utility_priority_invalid") == 1
    assert not report.is_valid


def test_a_finding_citing_an_unknown_scenario_is_warned(tmp_path: Path):
    rows = (
        "id,title,severity,quality_attribute,status,owner,due,recommendation,scenario\n"
        "AR-01,Duplicates,medium,Reliability,open,Ana Ruiz,2026-12-15,Add a key,UT-01\n"
        "AR-02,Grants,medium,Security,open,Ana Ruiz,2026-12-15,Revoke,UT-09\n"
    )
    report = _check(tmp_path, _with_tree(write_case(tmp_path, rows=rows)))
    messages = [issue.message for issue in report.issues if issue.rule == "review_scenario_unknown"]
    assert messages == ["Finding AR-02 cites scenario UT-09, which the utility tree does not list"]


def test_the_scaffold_has_the_atam_sections(tmp_path: Path):
    text = create_document_scaffold(tmp_path, "ledger", doc_type="arch-review")[0].read_text(encoding="utf-8")
    for anchor in ("sec-architectural_approaches", "sec-risk_themes"):
        assert anchor in text
    assert "<!-- utility-tree -->" in text
