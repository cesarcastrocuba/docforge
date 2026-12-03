"""Tests for the migration-plan document type: fields, generated tables and checks."""

from __future__ import annotations

import csv
from datetime import date, datetime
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
from docforge.packs.architecture.migration_plan import (
    MIGRATION_STRATEGIES,
    MigrationPlanFields,
    build_migration_inventory,
    build_migration_waves,
    build_strategy_summary,
    check_migration_plan,
    expand_migration_plan,
    normalize_strategy,
    workloads_from_rows,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]
HEADER = ["id", "name", "strategy", "wave", "depends_on", "complexity", "owner", "target"]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def write_workloads(root: Path, rows: list[list[str]]) -> Path:
    path = root / "workspace" / "migration-plan" / "case" / "data" / "workloads.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        writer.writerows(rows)
    return path


def make_project(tmp_path: Path, rows=None, **frontmatter) -> tuple[Path, Path]:
    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True)
    (root / "resources" / "contact.yaml").write_text(
        "name: Jane Doe\nemail: jane@example.com\nphone: '+34 600 000 000'\n",
        encoding="utf-8",
    )
    data = {}
    if rows is not None:
        write_workloads(root, rows)
        data["data"] = {"workloads": "data/workloads.csv"}

    merged = {
        "title": "Fictional migration",
        "doc_type": "migration-plan",
        "language": "en",
        "program": "Fictional programme",
        "start": "2026-01-01",
        "end": "2026-12-31",
        **frontmatter,
        **data,
    }
    draft = root / "workspace" / "migration-plan" / "case" / "draft.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        "---\n" + yaml.safe_dump(merged, sort_keys=False, allow_unicode=True) + "---\n\n",
        encoding="utf-8",
    )
    return root, draft


def append_body(draft: Path, body: str) -> Path:
    draft.write_text(draft.read_text(encoding="utf-8") + body, encoding="utf-8")
    return draft


def run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_migration_plan(ir, root=root, report=report)
    return report


def write_yaml_workloads(root: Path, rows: list[dict]) -> Path:
    path = root / "workspace" / "migration-plan" / "case" / "data" / "workloads.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(rows, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return path


def codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


# Registry and fields


def test_migration_plan_is_discovered_as_an_architecture_type():
    assert pack_for("migration-plan").name == "architecture"
    assert "migration-plan" in doc_types()
    assert pack_fields("migration-plan") is MigrationPlanFields
    model = frontmatter_model("migration-plan")
    assert {"title", "program", "version", "status", "owner", "start", "end", "data"} <= set(
        model.model_fields
    )


def test_migration_plan_fields_require_a_program_and_valid_dates():
    with pytest.raises(ValidationError):
        MigrationPlanFields.model_validate({})
    with pytest.raises(ValidationError):
        MigrationPlanFields.model_validate({"program": "  "})

    fields = MigrationPlanFields.model_validate(
        {
            "program": "  Order platform  ",
            "start": " 2026-01-12 ",
            "end": "2026-12-18",
            "owner": " ",
        }
    )
    assert fields.program == "Order platform"
    assert fields.start == "2026-01-12"
    assert fields.owner is None

    for bad in ("2026-13-01", "12/01/2026", "January 2026"):
        with pytest.raises(ValidationError):
            MigrationPlanFields.model_validate({"program": "P", "start": bad})
    with pytest.raises(ValidationError):
        MigrationPlanFields.model_validate(
            {"program": "P", "start": "2026-12-18", "end": "2026-01-12"}
        )
    with pytest.raises(ValidationError):
        MigrationPlanFields.model_validate({"program": "P", "adr_id": 1})


def test_migration_plan_accepts_yaml_dates(tmp_path: Path):
    fields = MigrationPlanFields.model_validate(
        {
            "program": "P",
            "start": date(2026, 1, 12),
            "end": datetime(2026, 12, 18, 9, 30),
        }
    )
    assert fields.start == "2026-01-12"
    assert fields.end == "2026-12-18"

    # An unquoted YAML date reaches the frontmatter model as a date object.
    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True)
    draft = root / "workspace" / "migration-plan" / "case" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: T\ndoc_type: migration-plan\nprogram: P\n"
        "start: 2026-01-12\nend: 2026-12-18\n---\n\n",
        encoding="utf-8",
    )
    frontmatter = parse_draft_markdown(draft, root=root).frontmatter
    assert frontmatter.start == "2026-01-12"
    assert frontmatter.end == "2026-12-18"


def test_strategy_names_are_normalised_to_the_seven_rs():
    assert normalize_strategy("Rehost") == "rehost"
    assert normalize_strategy("re-platform") == "replatform"
    assert normalize_strategy("re-architect") == "refactor"
    assert normalize_strategy("retain") == "retain"
    assert normalize_strategy("lift and shift") is None
    assert set(MIGRATION_STRATEGIES) == {
        "retire",
        "retain",
        "rehost",
        "relocate",
        "repurchase",
        "replatform",
        "refactor",
    }


def test_cover_fields_are_localised():
    fields = frontmatter_model("migration-plan").model_validate(
        {
            "title": "T",
            "doc_type": "migration-plan",
            "program": "Order Platform",
            "version": "1.0",
            "status": "review",
            "owner": "EA Office",
            "start": "2026-01-12",
            "end": "2026-12-18",
            "language": "en",
        }
    )
    assert fields.cover_meta == {
        "Program": "Order Platform",
        "Version": "1.0",
        "Status": "review",
        "Owner": "EA Office",
        "Start": "2026-01-12",
        "End": "2026-12-18",
    }
    spanish = frontmatter_model("migration-plan").model_validate(
        {"title": "T", "doc_type": "migration-plan", "program": "Plataforma", "language": "es"}
    )
    assert spanish.cover_meta == {"Programa": "Plataforma"}


# Scaffold


def test_migration_plan_scaffold_validates_in_english_and_spanish(tmp_path: Path):
    for language, title in (("en", "Waves and Schedule"), ("es", "Oleadas y Calendario")):
        (tmp_path / "resources").mkdir(exist_ok=True)
        draft = create_document_scaffold(
            tmp_path, f"case-{language}", doc_type="migration-plan", language=language
        )[0]
        text = draft.read_text(encoding="utf-8")
        assert title in text
        assert "<!-- migration-inventory -->" in text
        assert "<!-- migration-waves -->" in text
        assert "<!-- migration-strategy-summary -->" in text
        ir = parse_draft_markdown(draft, root=tmp_path)
        report = LongDocValidator().validate(ir, tmp_path)
        check_migration_plan(ir, root=tmp_path, report=report)
        errors = [issue for issue in report.issues if issue.level == "error"]
        assert errors == [], errors


# Preprocessor


def test_inventory_table_is_generated_sorted_by_wave(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            ["WL-02", "Second", "rehost", "2", "WL-01", "high", "Team B", "Cloud"],
            ["WL-01", "First", "retire", "1", "", "low", "Team A", "Retired"],
        ],
    )
    append_body(draft, "# Strategy {#sec-strategy_by_workload}\n\n<!-- migration-inventory -->\n")

    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- migration-inventory -->" not in content
    assert (
        "| ID | Workload | Strategy | Wave | Complexity | Owner | Target | Depends on |" in content
    )
    assert content.index("WL-01") < content.index("WL-02")
    assert "| WL-01 | First | Retire | 1 | Low | Team A | Retired | — |" in content
    assert "| WL-02 | Second | Rehost | 2 | High | Team B | Cloud | WL-01 |" in content
    assert ": Workload inventory {#tbl-migration-inventory}" in content


def test_waves_table_groups_the_workloads_of_each_wave(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            ["WL-01", "First", "retire", "1", "", "low", "Team A", "Retired"],
            ["WL-02", "Second", "rehost", "2", "WL-01", "medium", "Team B", "Cloud"],
            ["WL-03", "Third", "refactor", "2", "WL-02", "high", "Team C", "Managed"],
        ],
    )
    append_body(draft, "# Waves {#sec-waves_and_schedule}\n\n<!-- migration-waves -->\n")

    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| Wave | Workloads | Count |" in content
    assert "| 1 | WL-01 — First | 1 |" in content
    assert "| 2 | WL-02 — Second; WL-03 — Third | 2 |" in content
    assert ": Migration waves {#tbl-migration-waves}" in content


def test_strategy_summary_counts_each_r_with_locale_numbers(tmp_path: Path):
    rows = [
        ["WL-01", "One", "retire", "1", "", "low", "A", "X"],
        ["WL-02", "Two", "retire", "1", "", "low", "A", "X"],
        ["WL-03", "Three", "rehost", "1", "", "low", "A", "X"],
        ["WL-04", "Four", "retain", "1", "", "low", "A", "X"],
    ]
    root, draft = make_project(tmp_path, rows=rows)
    append_body(draft, "# Strategy {#sec-strategy_by_workload}\n\n<!-- migration-strategy-summary -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| Strategy | Workloads | Share |" in content
    for strategy in ("Retire", "Retain", "Rehost", "Relocate", "Repurchase", "Replatform", "Refactor"):
        assert f"| {strategy} |" in content
    assert "| Retire | 2 | 50.0% |" in content
    assert "| Rehost | 1 | 25.0% |" in content
    assert "| Relocate | 0 | 0.0% |" in content
    assert "| **Total** | **4** | **100.0%** |" in content
    assert ": Workloads per migration strategy {#tbl-migration-strategies}" in content

    spanish_root, spanish_draft = make_project(tmp_path / "es", rows=rows, language="es")
    append_body(
        spanish_draft,
        "# Estrategia {#sec-strategy_by_workload}\n\n<!-- migration-strategy-summary -->\n",
    )
    spanish = parse_draft_markdown(spanish_draft, root=spanish_root).markdown_content
    assert "| Estrategia | Cargas de trabajo | Porcentaje |" in spanish
    assert "| Retire | 2 | 50,0% |" in spanish
    assert "| **Total** | **4** | **100,0%** |" in spanish
    assert ": Cargas de trabajo por estrategia {#tbl-migration-strategies}" in spanish


def test_plan_without_data_explains_the_marker(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(draft, "# Waves {#sec-waves_and_schedule}\n\n<!-- migration-waves -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- migration-waves -->" not in content
    assert "No workloads declared" in content


def test_plan_tables_are_deterministic_from_any_row_order():
    rows = [
        {"id": "B", "name": "Two", "strategy": "retire", "wave": "2", "complexity": "high"},
        {"id": "A", "name": "One", "strategy": "rehost", "wave": "1", "complexity": "low"},
        {"id": "C", "name": "Three", "strategy": "rehost", "wave": "2", "complexity": "low"},
    ]
    for builder in (build_migration_inventory, build_migration_waves, build_strategy_summary):
        assert builder(workloads_from_rows(rows), "en") == builder(
            workloads_from_rows(list(reversed(rows))), "en"
        )


def test_expand_migration_plan_ignores_other_doc_types():
    assert (
        expand_migration_plan(
            markdown="<!-- migration-inventory -->",
            frontmatter=type("F", (), {"doc_type": "tco", "language": "en"})(),
            draft_path=Path("draft.md"),
        )
        == "<!-- migration-inventory -->"
    )


# Checks


def test_migration_unknown_strategy(tmp_path: Path):
    root, draft = make_project(
        tmp_path, rows=[["WL-01", "First", "lift and shift", "1", "", "low", "A", "X"]]
    )
    report = run_check(draft, root)
    assert "migration_unknown_strategy" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok", rows=[["WL-01", "First", "re-platform", "1", "", "low", "A", "X"]]
    )
    assert "migration_unknown_strategy" not in codes(run_check(draft, root))


def test_migration_unknown_dependency(tmp_path: Path):
    root, draft = make_project(
        tmp_path, rows=[["WL-01", "First", "rehost", "1", "WL-99", "low", "A", "X"]]
    )
    report = run_check(draft, root)
    assert "migration_unknown_dependency" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        rows=[["WL-01", "First", "rehost", "1", "WL-02", "low", "A", "X"],
              ["WL-02", "Second", "retire", "1", "", "low", "A", "Y"]],
    )
    assert "migration_unknown_dependency" not in codes(run_check(draft, root))

    # Dependencies resolve without regard to case, as duplicate ids do.
    root, draft = make_project(
        tmp_path / "casefold",
        rows=[["WL-01", "First", "rehost", "1", "wl-02", "low", "A", "X"],
              ["WL-02", "Second", "retire", "1", "", "low", "A", "Y"]],
    )
    assert "migration_unknown_dependency" not in codes(run_check(draft, root))


def test_migration_dependency_order(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            ["WL-01", "First", "rehost", "1", "WL-02", "low", "A", "X"],
            ["WL-02", "Second", "retire", "2", "", "low", "A", "Y"],
        ],
    )
    report = run_check(draft, root)
    assert "migration_dependency_order" in codes(report)
    assert not report.is_valid

    # The same wave is allowed: a workload may depend on a peer it ships with.
    root, draft = make_project(
        tmp_path / "ok",
        rows=[
            ["WL-01", "First", "rehost", "2", "WL-02", "low", "A", "X"],
            ["WL-02", "Second", "retire", "2", "", "low", "A", "Y"],
        ],
    )
    assert "migration_dependency_order" not in codes(run_check(draft, root))


def test_migration_dependency_cycle(tmp_path: Path):
    # A self-dependency is a cycle.
    root, draft = make_project(
        tmp_path, rows=[["WL-01", "First", "rehost", "1", "WL-01", "low", "A", "X"]]
    )
    report = run_check(draft, root)
    assert "migration_dependency_cycle" in codes(report)
    assert not report.is_valid

    # Two workloads that depend on each other form a cycle, even in different cases.
    root, draft = make_project(
        tmp_path / "pair",
        rows=[
            ["WL-01", "First", "rehost", "1", "wl-02", "low", "A", "X"],
            ["WL-02", "Second", "retire", "2", "WL-01", "low", "A", "Y"],
        ],
    )
    assert "migration_dependency_cycle" in codes(run_check(draft, root))

    # A chain in wave order does not.
    root, draft = make_project(
        tmp_path / "ok",
        rows=[
            ["WL-01", "First", "rehost", "1", "", "low", "A", "X"],
            ["WL-02", "Second", "retire", "2", "WL-01", "low", "A", "Y"],
        ],
    )
    assert "migration_dependency_cycle" not in codes(run_check(draft, root))


def test_migration_rollback_empty_is_a_warning(tmp_path: Path):
    root, draft = make_project(
        tmp_path, rows=[["WL-01", "First", "retire", "1", "", "low", "A", "X"]]
    )
    append_body(draft, "# Rollback {#sec-rollback}\n\n<!-- how each wave is reversed -->\n")
    report = run_check(draft, root)
    assert "migration_rollback_empty" in codes(report)
    assert report.is_valid

    root, draft = make_project(
        tmp_path / "ok", rows=[["WL-01", "First", "retire", "1", "", "low", "A", "X"]]
    )
    append_body(
        draft,
        "# Rollback {#sec-rollback}\n\nRestore the DNS record and drain the target.\n",
    )
    assert "migration_rollback_empty" not in codes(run_check(draft, root))


def test_migration_rollback_uses_the_anchored_section_or_an_exact_title(tmp_path: Path):
    rows = [["WL-01", "First", "retire", "1", "", "low", "A", "X"]]
    # An empty subheading that mentions rollback must not stand in for the section.
    root, draft = make_project(tmp_path / "decoy", rows=rows)
    append_body(
        draft,
        "# Cutover {#sec-cutover}\n\n## Rollback plan for wave 1\n\n<!-- to do -->\n"
        "# Rollback {#sec-rollback}\n\nRestore the DNS record.\n",
    )
    assert "migration_rollback_empty" not in codes(run_check(draft, root))

    # Without the anchor, the heading title must match exactly, numbers aside.
    root, draft = make_project(tmp_path / "title", rows=rows)
    append_body(draft, "# 8. Rollback\n\nRestore the DNS record.\n")
    assert "migration_rollback_empty" not in codes(run_check(draft, root))

    root, draft = make_project(tmp_path / "title-empty", rows=rows)
    append_body(draft, "# 8. Rollback\n\n<!-- how each wave is reversed -->\n")
    assert "migration_rollback_empty" in codes(run_check(draft, root))

    # A title that merely starts with the word is not the section.
    root, draft = make_project(tmp_path / "not-exact", rows=rows)
    append_body(draft, "# Rollback policy\n\n<!-- to do -->\n")
    assert "migration_rollback_empty" not in codes(run_check(draft, root))


def test_migration_data_reports_malformed_rows(tmp_path: Path):
    root, draft = make_project(
        tmp_path, rows=[["WL-01", "First", "rehost", "later", "", "low", "A", "X"]]
    )
    report = run_check(draft, root)
    assert "migration_data" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "duplicate",
        rows=[
            ["WL-01", "First", "rehost", "1", "", "low", "A", "X"],
            ["WL-01", "Again", "retire", "1", "", "low", "A", "Y"],
        ],
    )
    assert "migration_data" in codes(run_check(draft, root))

    # Ids are unique without regard to case, so a case-only duplicate is ambiguous.
    root, draft = make_project(
        tmp_path / "casefold-duplicate",
        rows=[
            ["WL-01", "First", "rehost", "1", "", "low", "A", "X"],
            ["wl-01", "Again", "retire", "1", "", "low", "A", "Y"],
        ],
    )
    assert "migration_data" in codes(run_check(draft, root))

    root, draft = make_project(
        tmp_path / "wave-zero",
        rows=[["WL-01", "First", "rehost", "0", "", "low", "A", "X"]],
    )
    assert "migration_data" in codes(run_check(draft, root))


def test_wave_accepts_an_integral_float_from_yaml(tmp_path: Path):
    rows = [
        {
            "id": "WL-01",
            "name": "First",
            "strategy": "rehost",
            "wave": 2.0,
            "complexity": "low",
        }
    ]
    root, draft = make_project(tmp_path, data={"workloads": "data/workloads.yaml"})
    write_yaml_workloads(root, rows)
    append_body(draft, "# Waves {#sec-waves_and_schedule}\n\n<!-- migration-waves -->\n")

    assert "migration_data" not in codes(run_check(draft, root))
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "| 2 | WL-01 — First | 1 |" in content

    bad = tmp_path / "half"
    root, draft = make_project(bad, data={"workloads": "data/workloads.yaml"})
    write_yaml_workloads(root, [{**rows[0], "wave": 2.5}])
    assert "migration_data" in codes(run_check(draft, root))


def test_migration_without_data_has_only_the_rollback_warning(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(draft, "# Rollback {#sec-rollback}\n\nA plan exists.\n")
    report = run_check(draft, root)
    assert codes(report) == []
    assert report.is_valid


# Example


def test_migration_plan_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "migration-plan"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "workloads.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        assert (example / "draft.docx").is_file()
        assert (example / "draft.pdf").is_file()

        report = api.validate(example, generate_previews=False)
        errors = [problem for problem in report.problems if problem.severity == "error"]
        assert errors == [], errors
        warnings = [problem for problem in report.problems if problem.severity == "warning"]
        assert warnings == [], warnings

        diagrams = api.diagram(example / "draft.md", check=True)
        assert diagrams.ok
        assert [p for p in diagrams.problems if p.severity in ("error", "warning")] == []
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                path.unlink()
