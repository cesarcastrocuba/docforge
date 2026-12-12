"""Tests for Technology Evaluation (tech-eval) document type."""

from __future__ import annotations

from pathlib import Path

import pytest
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
from docforge.packs.architecture.tech_eval import (
    TECH_EVAL_MATRIX_MARKER,
    TechEvalFields,
    check_tech_eval,
    compute_scores_matrix,
    expand_tech_eval_matrix,
    parse_scale,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def test_tech_eval_discovery_and_fields():
    assert "tech-eval" in doc_types()
    assert pack_for("tech-eval").name == "architecture"

    fields_cls = pack_fields("tech-eval")
    assert fields_cls is not None
    assert fields_cls.__name__ == "TechEvalFields"

    # Valid model validation
    valid_data = {
        "question": "Which database engine should we adopt?",
        "options": ["PostgreSQL", "MongoDB"],
        "scale": "1-5",
        "recommendation": "PostgreSQL",
    }
    m = TechEvalFields.model_validate(valid_data)
    assert m.question == "Which database engine should we adopt?"
    assert m.options == ["PostgreSQL", "MongoDB"]
    assert m.scale == "1-5"
    assert m.recommendation == "PostgreSQL"

    # Missing question
    with pytest.raises(ValidationError):
        TechEvalFields.model_validate({"options": ["A", "B"], "recommendation": "A"})

    # Missing options
    with pytest.raises(ValidationError):
        TechEvalFields.model_validate({"question": "Q?", "recommendation": "A"})

    # Missing recommendation
    with pytest.raises(ValidationError):
        TechEvalFields.model_validate({"question": "Q?", "options": ["A", "B"]})

    # Unknown field forbidden
    with pytest.raises(ValidationError):
        TechEvalFields.model_validate({**valid_data, "extra_unknown": "val"})

    # Merged frontmatter model
    merged = frontmatter_model("tech-eval")
    assert {"title", "doc_type", "question", "options", "scale", "recommendation"} <= set(merged.model_fields)


def test_scale_parsing():
    assert parse_scale("1-5") == (1.0, 5.0)
    assert parse_scale("1-10") == (1.0, 10.0)
    assert parse_scale("0-5") == (0.0, 5.0)
    assert parse_scale("invalid") == (1.0, 5.0)


def test_tech_eval_scaffold_validation_es_and_en(tmp_path: Path):
    # English scaffold
    scaffold_en = create_document_scaffold(tmp_path, "db-selection", doc_type="tech-eval", language="en")
    draft_en = scaffold_en[0]
    assert draft_en.is_file()
    ir_en = parse_draft_markdown(draft_en, root=tmp_path)
    report_en = LongDocValidator().validate(ir_en, root=tmp_path)
    check_tech_eval(ir_en, root=tmp_path, report=report_en)
    errors_en = [i for i in report_en.issues if i.level == "error"]
    assert not errors_en, f"English scaffold had errors: {errors_en}"

    # Spanish scaffold
    scaffold_es = create_document_scaffold(tmp_path, "seleccion-bd", doc_type="tech-eval", language="es")
    draft_es = scaffold_es[0]
    assert draft_es.is_file()
    ir_es = parse_draft_markdown(draft_es, root=tmp_path)
    report_es = LongDocValidator().validate(ir_es, root=tmp_path)
    check_tech_eval(ir_es, root=tmp_path, report=report_es)
    errors_es = [i for i in report_es.issues if i.level == "error"]
    assert not errors_es, f"Spanish scaffold had errors: {errors_es}"


def test_tech_eval_preprocessor_formatting():
    rows = [
        {"criterion": "Latency", "group": "Performance", "weight": "0.60", "OptA": "5", "OptB": "3"},
        {"criterion": "Cost", "group": "Cost", "weight": "0.40", "OptA": "3", "OptB": "5"},
    ]
    # English
    table_en, totals_en, top_en = compute_scores_matrix(rows, ["OptA", "OptB"], "1-5", language="en")
    assert "Criterion" in table_en
    assert "Weighted Total" in table_en
    # OptA total: 0.60*5 + 0.40*3 = 3.0 + 1.2 = 4.20
    # OptB total: 0.60*3 + 0.40*5 = 1.8 + 2.0 = 3.80
    assert "**4.20**" in table_en
    assert "3.80" in table_en
    assert top_en == ["OptA"]

    # Spanish
    table_es, totals_es, top_es = compute_scores_matrix(rows, ["OptA", "OptB"], "1-5", language="es")
    assert "Criterio" in table_es
    assert "Total ponderado" in table_es
    assert "**4,20**" in table_es
    assert "3,80" in table_es
    assert top_es == ["OptA"]


def test_tech_eval_preprocessor_expand_marker(tmp_path: Path):
    csv_file = tmp_path / "scores.csv"
    csv_file.write_text(
        "criterion,group,weight,Postgres,Mongo\n"
        "ACID,Functional,50,5,2\n"
        "Scale,Performance,50,3,5\n",
        encoding="utf-8",
    )
    draft_file = tmp_path / "draft.md"
    draft_file.write_text(
        "---\n"
        "title: DB Eval\n"
        "doc_type: tech-eval\n"
        "question: Which DB?\n"
        "options: ['Postgres', 'Mongo']\n"
        "recommendation: Postgres\n"
        "language: en\n"
        "data:\n"
        "  scores: scores.csv\n"
        "---\n\n"
        "<!-- tech-eval-matrix -->\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft_file, root=tmp_path, expand_data=False)
    expanded = expand_tech_eval_matrix(
        markdown=ir.markdown_content,
        frontmatter=ir.frontmatter,
        draft_path=draft_file,
        root=tmp_path,
    )
    assert TECH_EVAL_MATRIX_MARKER not in expanded
    assert "| Criterion | Group | Weight | Postgres | Mongo |" in expanded
    assert "**Weighted Total**" in expanded


def test_tech_eval_checks_unknown_option(tmp_path: Path):
    draft_file = tmp_path / "draft.md"
    draft_file.write_text(
        "---\n"
        "title: Bad Option Eval\n"
        "doc_type: tech-eval\n"
        "question: Which DB?\n"
        "options: ['Postgres', 'Mongo']\n"
        "recommendation: Redis\n"
        "---\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft_file, root=tmp_path)
    report = ValidationReport(target_path=draft_file, is_valid=True)
    check_tech_eval(ir, root=tmp_path, report=report)
    assert not report.is_valid
    assert any(i.rule == "tech_eval_unknown_option" for i in report.issues)


def test_tech_eval_checks_weights_total(tmp_path: Path):
    # Firing: weights sum to 80 (not 100 or 1.0)
    csv_file = tmp_path / "scores_bad_weight.csv"
    csv_file.write_text(
        "criterion,group,weight,OptA,OptB\n"
        "Crit1,GroupA,40,4,4\n"
        "Crit2,GroupA,40,4,4\n",
        encoding="utf-8",
    )
    draft_file = tmp_path / "draft.md"
    draft_file.write_text(
        "---\n"
        "title: Bad Weights\n"
        "doc_type: tech-eval\n"
        "question: Which?\n"
        "options: ['OptA', 'OptB']\n"
        "recommendation: OptA\n"
        "data:\n"
        "  scores: scores_bad_weight.csv\n"
        "---\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft_file, root=tmp_path)
    report = ValidationReport(target_path=draft_file, is_valid=True)
    check_tech_eval(ir, root=tmp_path, report=report)
    assert not report.is_valid
    assert any(i.rule == "tech_eval_weights_total" for i in report.issues)


def test_tech_eval_checks_score_missing_and_range(tmp_path: Path):
    # Missing score for OptB and score 9 outside scale 1-5 for OptA
    csv_file = tmp_path / "scores_invalid.csv"
    csv_file.write_text(
        "criterion,group,weight,OptA,OptB\n"
        "Crit1,GroupA,50,9,3\n"
        "Crit2,GroupA,50,4,\n",
        encoding="utf-8",
    )
    draft_file = tmp_path / "draft.md"
    draft_file.write_text(
        "---\n"
        "title: Invalid Scores\n"
        "doc_type: tech-eval\n"
        "question: Which?\n"
        "options: ['OptA', 'OptB']\n"
        "scale: '1-5'\n"
        "recommendation: OptA\n"
        "data:\n"
        "  scores: scores_invalid.csv\n"
        "---\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft_file, root=tmp_path)
    report = ValidationReport(target_path=draft_file, is_valid=True)
    check_tech_eval(ir, root=tmp_path, report=report)
    assert not report.is_valid
    rules = [i.rule for i in report.issues]
    assert "tech_eval_score_range" in rules
    assert "tech_eval_score_missing" in rules


def test_tech_eval_checks_not_top(tmp_path: Path):
    csv_file = tmp_path / "scores.csv"
    csv_file.write_text(
        "criterion,group,weight,Winner,Loser\n"
        "Perf,Perf,100,5,2\n",
        encoding="utf-8",
    )
    # Firing: Loser is recommended and recommendation section does not mention Winner
    draft_unexplained = tmp_path / "draft_unexplained.md"
    draft_unexplained.write_text(
        "---\n"
        "title: Eval\n"
        "doc_type: tech-eval\n"
        "question: Which?\n"
        "options: ['Winner', 'Loser']\n"
        "recommendation: Loser\n"
        "data:\n"
        "  scores: scores.csv\n"
        "---\n\n"
        "# Recommendation {#sec-recommendation}\n"
        "We recommend Loser for internal familiarity.\n",
        encoding="utf-8",
    )
    ir_unexp = parse_draft_markdown(draft_unexplained, root=tmp_path)
    report_unexp = ValidationReport(target_path=draft_unexplained, is_valid=True)
    check_tech_eval(ir_unexp, root=tmp_path, report=report_unexp)
    assert any(i.rule == "tech_eval_not_top" for i in report_unexp.issues)

    # Not firing: Loser is recommended but recommendation section explicitly explains why Winner was bypassed
    draft_explained = tmp_path / "draft_explained.md"
    draft_explained.write_text(
        "---\n"
        "title: Eval\n"
        "doc_type: tech-eval\n"
        "question: Which?\n"
        "options: ['Winner', 'Loser']\n"
        "recommendation: Loser\n"
        "data:\n"
        "  scores: scores.csv\n"
        "---\n\n"
        "# Recommendation {#sec-recommendation}\n"
        "Although Winner scored higher, we recommend Loser due to existing vendor licensing.\n",
        encoding="utf-8",
    )
    ir_exp = parse_draft_markdown(draft_explained, root=tmp_path)
    report_exp = ValidationReport(target_path=draft_explained, is_valid=True)
    check_tech_eval(ir_exp, root=tmp_path, report=report_exp)
    assert not any(i.rule == "tech_eval_not_top" for i in report_exp.issues)


def test_tech_eval_checks_related_adr(tmp_path: Path):
    # ADR 1 exists
    adr_dir = tmp_path / "workspace" / "adr" / "0001-use-postgresql"
    adr_dir.mkdir(parents=True)
    (adr_dir / "draft.md").write_text("---\ntitle: DB\ndoc_type: adr\nadr_id: 1\n---\n", encoding="utf-8")

    # Firing: related_adr 99 is unknown
    bad_file = tmp_path / "draft_unknown_adr.md"
    bad_file.write_text(
        "---\n"
        "title: Eval\n"
        "doc_type: tech-eval\n"
        "question: Which?\n"
        "options: ['A', 'B']\n"
        "recommendation: A\n"
        "related_adr: 99\n"
        "---\n",
        encoding="utf-8",
    )
    ir_bad = parse_draft_markdown(bad_file, root=tmp_path)
    report_bad = ValidationReport(target_path=bad_file, is_valid=True)
    check_tech_eval(ir_bad, root=tmp_path, report=report_bad)
    assert not report_bad.is_valid
    assert any(i.rule == "tech_eval_adr_unknown" for i in report_bad.issues)

    # Not firing: related_adr 1 is known
    ok_file = tmp_path / "draft_ok_adr.md"
    ok_file.write_text(
        "---\n"
        "title: Eval\n"
        "doc_type: tech-eval\n"
        "question: Which?\n"
        "options: ['A', 'B']\n"
        "recommendation: A\n"
        "related_adr: 1\n"
        "---\n",
        encoding="utf-8",
    )
    ir_ok = parse_draft_markdown(ok_file, root=tmp_path)
    report_ok = ValidationReport(target_path=ok_file, is_valid=True)
    check_tech_eval(ir_ok, root=tmp_path, report=report_ok)
    assert not any(i.rule == "tech_eval_adr_unknown" for i in report_ok.issues)


def test_tech_eval_example_builds():
    root = Path(__file__).resolve().parent.parent
    example_dir = root / "examples" / "architecture" / "tech-eval"
    assert example_dir.is_dir()
    res = api.build(example_dir, formats=["docx", "pdf"])
    assert res.ok, f"Build failed: {res.problems}"
    assert any(a.endswith(".docx") for a in res.artifacts)
    assert any(a.endswith(".pdf") for a in res.artifacts)

    # Validate example passes with no errors
    ir = parse_draft_markdown(example_dir / "draft.md", root=root)
    report = LongDocValidator().validate(ir, root=root)
    check_tech_eval(ir, root=root, report=report)
    errors = [i for i in report.issues if i.level == "error"]
    assert not errors, f"Tech-eval example had validation errors: {errors}"
