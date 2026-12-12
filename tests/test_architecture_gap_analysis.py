"""Tests for the gap-analysis document type of the architecture pack."""

from __future__ import annotations

import shutil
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
from docforge.packs.architecture.gap_analysis import (
    GapAnalysisFields,
    build_consolidated,
    build_matrices,
    build_summary,
    change,
    check_gap_analysis,
    expand_gap_analysis,
    normalize_domain,
    normalize_resolution,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "gap-analysis"

BLOCKS = [
    {"id": "A-01", "name": "ERP order module", "domain": "application", "baseline": "yes", "target": "no",
     "resolution": "eliminate", "solution": "Replace it", "depends_on": "A-02"},
    {"id": "A-02", "name": "Order service", "domain": "application", "baseline": "no", "target": "yes",
     "resolution": "develop", "solution": "Build it", "work_package": "WP-1"},
    {"id": "A-03", "name": "Web storefront", "domain": "application", "baseline": "yes", "target": "yes"},
]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _draft(root: Path, rows) -> Path:
    folder = root / "workspace" / "gap-analysis" / "case"
    (folder / "data").mkdir(parents=True, exist_ok=True)
    (folder / "data" / "blocks.yaml").write_text(yaml.safe_dump(rows), encoding="utf-8")
    front = {"title": "G", "doc_type": "gap-analysis", "language": "en", "data": {"blocks": "data/blocks.yaml"}}
    draft = folder / "draft.md"
    draft.write_text("---\n" + yaml.safe_dump(front) + "---\n\n# Gap Matrices\n", encoding="utf-8")
    return draft


def _codes(root: Path, rows) -> list[str]:
    draft = _draft(root, rows)
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_gap_analysis(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_gap_analysis_is_discovered_with_its_fields():
    assert pack_for("gap-analysis").name == "architecture"
    assert "gap-analysis" in doc_types()
    assert pack_fields("gap-analysis") is GapAnalysisFields
    assert {"scope", "baseline_date", "target_date"} <= set(frontmatter_model("gap-analysis").model_fields)
    with pytest.raises(ValidationError):
        GapAnalysisFields.model_validate({"unknown": 1})


@pytest.mark.parametrize("language,heading", [("en", "Gap Matrices"), ("es", "Matrices de Brechas")])
def test_scaffold_validates_in_en_and_es(tmp_path, language, heading):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "orders", doc_type="gap-analysis", language=language)[0]
    assert heading in path.read_text(encoding="utf-8")
    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("gap-analysis", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)
    assert [issue for issue in report.issues if issue.level == "error"] == []


@pytest.mark.parametrize(
    "raw,expected",
    [("Aplicaciones", "application"), ("infrastructure", "technology"), ("Data", "data"), ("security", None)],
)
def test_domains(raw, expected):
    assert normalize_domain(raw) == expected


@pytest.mark.parametrize("raw,expected", [("buy", "procure"), ("Omission", "reinstate"), ("retire", "eliminate"), ("x", None)])
def test_resolutions(raw, expected):
    assert normalize_resolution(raw) == expected


def test_change_follows_the_baseline_and_target_flags():
    assert [change(row) for row in BLOCKS] == ["eliminated", "new", "included"]
    assert change({"baseline": "no", "target": "no"}) is None


def test_a_consistent_analysis_passes(tmp_path):
    assert _codes(tmp_path, BLOCKS) == []


@pytest.mark.parametrize(
    "index,change_,code",
    [
        (0, {"resolution": ""}, "gap_elimination_unresolved"),
        (0, {"resolution": "procure"}, "gap_resolution_invalid"),
        (0, {"resolution": "reinstate"}, "gap_accidental_omission"),
        (1, {"resolution": ""}, "gap_new_unresolved"),
        (1, {"resolution": "eliminate"}, "gap_resolution_invalid"),
        (1, {"resolution": "maybe"}, "gap_resolution_invalid"),
        (2, {"resolution": "develop"}, "gap_resolution_unused"),
        (0, {"solution": ""}, "gap_solution_missing"),
        (0, {"domain": "security"}, "gap_domain_invalid"),
        (0, {"baseline": "perhaps"}, "gap_flag_invalid"),
        (2, {"baseline": "no", "target": "no"}, "gap_block_absent"),
        (0, {"depends_on": "Z-9"}, "gap_dependency_unknown"),
        (0, {"depends_on": "A-01"}, "gap_dependency_self"),
        (0, {"category": "morale"}, "gap_category_unknown"),
        (0, {"id": ""}, "gap_block_id_missing"),
    ],
)
def test_each_rule_fires(tmp_path, index, change_, code):
    rows = [dict(row) for row in BLOCKS]
    rows[index].update(change_)
    assert code in _codes(tmp_path, rows)


def test_duplicates_and_wide_matrices(tmp_path):
    assert "gap_block_duplicate" in _codes(tmp_path, BLOCKS + [dict(BLOCKS[2])])
    wide = [
        {"id": f"T-{n}", "name": f"Block {n}", "domain": "technology", "baseline": "yes", "target": "yes"}
        for n in range(7)
    ]
    assert "gap_matrix_wide" in _codes(tmp_path, wide)


def test_the_matrix_follows_togaf():
    matrix = build_matrices(BLOCKS, "en")
    header = matrix.splitlines()[0]
    # Target blocks across the top, then the Eliminated column.
    assert header.index("Order service") < header.index("Web storefront") < header.index("Eliminated")
    rows = [line for line in matrix.splitlines() if line.startswith("| **")]
    assert rows[0].startswith("| **ERP order module**") and "Correctly eliminated" in rows[0]
    assert "Included" in rows[1]
    assert rows[-1].startswith("| **New**") and "Develop" in rows[-1]
    assert "{#tbl-gap-matrix-application}" in matrix
    spanish = build_matrices(BLOCKS, "es")
    assert "Eliminado correctamente" in spanish and "| **Nuevo**" in spanish and "Desarrollar" in spanish


def test_summary_and_consolidated_tables():
    summary = build_summary(BLOCKS, "en")
    assert "| Application | 1 | 1 | 1 | 2 |" in summary
    consolidated = build_consolidated(BLOCKS, "en")
    assert "Potential solutions" in consolidated and "Dependencies" in consolidated
    assert "Eliminated: ERP order module" in consolidated and "Order service" in consolidated
    assert "(work package WP-1)" in consolidated
    assert "Web storefront" not in consolidated
    assert "Brechas, soluciones y dependencias consolidadas" in build_consolidated(BLOCKS, "es")
    assert "No gaps" in build_consolidated([BLOCKS[2]], "en")


def test_markers_without_data_leave_a_note(tmp_path):
    draft = _draft(tmp_path, BLOCKS)
    ir = parse_draft_markdown(draft, root=tmp_path)
    text = expand_gap_analysis(markdown="<!-- gap-matrix -->", frontmatter=ir.frontmatter, draft_path=draft, root=tmp_path)
    assert "Included" in text


def test_example_builds_and_validates():
    assert (EXAMPLE / "data" / "blocks.csv").is_file()
    try:
        assert api.build(EXAMPLE, formats=["docx", "pdf"]).ok
        report = api.validate(EXAMPLE, generate_previews=False)
        assert report.ok
        assert [problem for problem in report.problems if problem.severity in ("error", "warning")] == []
    finally:
        for path in EXAMPLE.rglob("*"):
            if path.is_file() and (path.suffix in (".pdf", ".docx") or path.name == ".build.json"):
                path.unlink(missing_ok=True)
        shutil.rmtree(EXAMPLE / "previews", ignore_errors=True)
